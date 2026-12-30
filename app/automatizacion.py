"""Genera specs por RF, datos, consultas y la hoja de pasos de automatización."""
from __future__ import annotations

import json
import re
from collections import defaultdict

import parse as parselib
import yaml

from app import automatizacion_ts, storage, testsuite
from app.estado import Proyecto

DATO_RX = re.compile(r'datos? "([^"]+)"')
CONSULTA_RX = re.compile(r'consulta "([^"]+)"')


def catalogo() -> list[dict]:
    return json.loads((automatizacion_ts.PLANTILLAS / "pasos.json").read_text(encoding="utf-8"))


def preparada(p: Proyecto) -> bool:
    return ((p.data.get("automatizacion") or {}).get("motor") == automatizacion_ts.MOTOR
            and (p.dir / "casos" / "playwright" / "playwright.config.ts").is_file())


def plantilla(texto: str) -> str:
    t = re.sub(r'"[^"]*"', '"{valor}"', texto)
    return re.sub(r"\b\d+\b", "{n}", t)


def _coincide(texto: str, compilados):
    for paso, comp in compilados:
        resultado = comp.parse(texto)
        if resultado is not None:
            return paso, resultado.named
    return None, {}


def actualizar_plantillas(p: Proyecto) -> None:
    automatizacion_ts.actualizar_plantillas(p)


def generar(p: Proyecto, log=print) -> dict:
    ruta = p.testsuite
    casos = testsuite.leer_casos(ruta)
    definiciones = _definiciones(p)
    compilados = [(c, parselib.compile(c["patron"])) for c in catalogo()]
    por_rf = defaultdict(list)
    for c in casos:
        por_rf[c["rf"] or "SIN-RF"].append(c)
    specs = defaultdict(list)
    titulos = _titulos_rf(p)
    usados_datos, usados_sql = set(), set()
    uso = {"datos": {}, "consultas": {}}
    inventario: dict[str, dict] = {}
    automatizado: dict[str, str] = {}
    for rf, cs in sorted(por_rf.items()):
        for c in cs:
            pasos, _ = testsuite.separar_gherkin(c["gherkin"])
            pasos_ts, pendientes_ts = [], []
            for palabra, texto in pasos:
                for n in _nombres(DATO_RX, texto):
                    usados_datos.add(n)
                    uso["datos"].setdefault(n, set()).add(c["caso"])
                for n in _nombres(CONSULTA_RX, texto):
                    usados_sql.add(n)
                    uso["consultas"].setdefault(n, set()).add(c["caso"])
                paso, argumentos = _coincide(texto, compilados)
                patron = paso["patron"] if paso else None
                if paso:
                    pasos_ts.append({"texto": f"{palabra} {texto}", "accion": paso["funcion"],
                                     "parametros": argumentos})
                else:
                    pendientes_ts.append(f"{palabra} {texto}")
                clave = patron or plantilla(texto)
                inv = inventario.setdefault(clave, {"tipo": palabra, "ejemplo": texto, "casos": [],
                                                    "existe": bool(patron)})
                if c["caso"] not in inv["casos"]:
                    inv["casos"].append(c["caso"])
            if not pasos:
                pendientes_ts.append("Sin pasos Gherkin")
            specs[rf].append({"id": c["caso"], "titulo": f"{c['caso']} · {c['escenario']}",
                              "pasos": pasos_ts, "pendientes": pendientes_ts})
            automatizado[c["caso"]] = "No" if pendientes_ts else "Si"

    # ---------------- datos y consultas (no se sobreescriben los que ya existen)
    pend_datos = _escribir_datos(p, usados_datos, definiciones["datos"])
    pend_sql = _escribir_sql(p, usados_sql, definiciones["consultas"])

    automatizacion_ts.generar(p, specs, titulos)

    # ---------------- hoja Pasos automatización + columna K
    filas = []
    orden = sorted(inventario.items(), key=lambda kv: (not kv[1]["existe"], -len(kv[1]["casos"])))
    for i, (frase, inv) in enumerate(orden, start=1):
        filas.append([i, "Dado" if inv["tipo"] == "Dado" else inv["tipo"], frase, inv["ejemplo"],
                      "Existente (reutilizado)" if inv["existe"] else "Nuevo: por programar",
                      ", ".join(inv["casos"]), len(inv["casos"])])
    testsuite.escribir_pasos(ruta, filas, automatizado)
    res = {"motor": automatizacion_ts.MOTOR, "casos": len(casos), "automatizados": sum(v == "Si" for v in automatizado.values()),
           "pasos_total": len(inventario), "pasos_existentes": sum(i["existe"] for i in inventario.values()),
           "pasos_por_programar": [f for f, i in inventario.items() if not i["existe"]],
           "uso": {k: {n: sorted(cs) for n, cs in v.items()} for k, v in uso.items()},
           "datos_pendientes": pend_datos, "consultas_pendientes": pend_sql, "rfs": sorted(por_rf)}
    log(f"Automatización: {res['automatizados']}/{res['casos']} casos con todos sus pasos programados; "
        f"{res['pasos_existentes']}/{res['pasos_total']} frases existen en la biblioteca.")
    return res


def aplicar(p: Proyecto, log=print) -> dict:
    """Genera Playwright Test con el lock del proyecto tomado."""
    res = generar(p, log)
    storage.subir(p.dir / "casos")
    storage.sincronizar_archivo(p.testsuite)
    p.data.update(etapa="automatizado", automatizacion=res)
    p.guardar()
    return res


def _nombres(patron, texto: str):
    return [n for n in patron.findall(texto) if re.fullmatch(r"[\w.-]{1,80}", n) and n not in (".", "..")]


def _definiciones(p: Proyecto) -> dict:
    out = {"datos": {}, "consultas": {}}
    if p.analisis_json.exists():
        data = json.loads(p.analisis_json.read_text(encoding="utf-8"))
        for c in data.get("casos", []):
            for d in c.get("datos", []):
                out["datos"].setdefault(d["nombre"], {x["campo"]: x["valor"] for x in d["campos"]})
            for q in c.get("consultas", []):
                out["consultas"].setdefault(q["nombre"], q)
    return out


def _titulos_rf(p: Proyecto) -> dict:
    if p.analisis_json.exists():
        data = json.loads(p.analisis_json.read_text(encoding="utf-8"))
        return {r["rf"]: r["titulo"] for r in data.get("analisis", {}).get("requerimientos", [])}
    return {}


def _escribir_datos(p: Proyecto, usados: set, defs: dict) -> list[str]:
    d = p.dir / "casos" / "datos"
    d.mkdir(parents=True, exist_ok=True)
    pendientes = []
    for nombre in sorted(usados):
        f = d / f"{nombre}.yaml"
        if not f.exists():
            campos = defs.get(nombre) or {"Campo de ejemplo": "POR_DEFINIR"}
            f.write_text("# Dato de prueba usado por los pasos 'completo el formulario con los datos'.\n"
                         "# Clave = etiqueta del campo en pantalla; valor = lo que se escribe o selecciona.\n"
                         + yaml.safe_dump({"campos": campos}, allow_unicode=True, sort_keys=False), encoding="utf-8")
        if "POR_DEFINIR" in f.read_text(encoding="utf-8"):
            pendientes.append(f.name)
    return pendientes


def _escribir_sql(p: Proyecto, usados: set, defs: dict) -> list[str]:
    d = p.dir / "casos" / "sql"
    d.mkdir(parents=True, exist_ok=True)
    pendientes = []
    for nombre in sorted(usados):
        f = d / f"{nombre}.sql"
        if not f.exists():
            q = defs.get(nombre, {})
            sql = (q.get("sql") or "POR_DEFINIR").strip().rstrip(";")
            f.write_text(f"-- Consulta de solo lectura usada por los pasos Gherkin.\n"
                         f"-- esquema: {q.get('esquema') or 'POR_DEFINIR'}\n"
                         f"-- esperado: {q.get('esperado') or '>=1'}\n"
                         f"-- mock: \n{sql};\n", encoding="utf-8")
        if "POR_DEFINIR" in f.read_text(encoding="utf-8"):
            pendientes.append(f.name)
    return pendientes

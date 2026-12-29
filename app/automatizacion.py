"""Paso 'Automatizar': .feature por RF, datos .yaml, consultas .sql, inventario de pasos y columna K."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import parse as parselib
import yaml

from app import storage, testsuite
from app.estado import RAIZ, Proyecto

DATO_RX = re.compile(r'datos? "([^"]+)"')
CONSULTA_RX = re.compile(r'consulta "([^"]+)"')


def catalogo(proyecto: Proyecto | None = None) -> list[dict]:
    """Frases programadas: biblioteca común + pasos.py del proyecto (si existe)."""
    if str(RAIZ) not in sys.path:
        sys.path.insert(0, str(RAIZ))
    from qa_core import pasos_comunes
    vistos = {c["patron"] for c in pasos_comunes.CATALOGO}
    cat = [dict(c, origen="Biblioteca común") for c in pasos_comunes.CATALOGO]
    if proyecto:
        f = proyecto.dir / "pasos.py"
        if f.exists():
            antes = len(pasos_comunes.CATALOGO)
            spec = importlib.util.spec_from_file_location(f"pasos_{proyecto.slug.replace('-', '_')}", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            nuevos = pasos_comunes.CATALOGO[antes:]
            del pasos_comunes.CATALOGO[antes:]   # no contaminar la biblioteca común
            cat += [dict(c, origen="Proyecto") for c in nuevos if c["patron"] not in vistos]
    return cat


def plantilla(texto: str) -> str:
    t = re.sub(r'"[^"]*"', '"{valor}"', texto)
    return re.sub(r"\b\d+\b", "{n}", t)


def _coincide(texto: str, compilados) -> str | None:
    for patron, comp in compilados:
        if comp.parse(texto) is not None:
            return patron
    return None


def generar(p: Proyecto, log=print) -> dict:
    ruta = p.testsuite
    casos = testsuite.leer_casos(ruta)
    definiciones = _definiciones(p)
    cat = catalogo(p)
    compilados = [(c["patron"], parselib.compile(c["patron"])) for c in cat]

    # ---------------- features por RF
    fdir = p.dir / "casos" / "features"
    fdir.mkdir(parents=True, exist_ok=True)
    for viejo in fdir.glob("*.feature"):
        viejo.unlink()
    por_rf = defaultdict(list)
    for c in casos:
        por_rf[c["rf"] or "SIN-RF"].append(c)
    titulos = _titulos_rf(p)
    usados_datos, usados_sql = set(), set()
    uso = {"datos": {}, "consultas": {}}
    inventario: dict[str, dict] = {}
    automatizado: dict[str, str] = {}
    for rf, cs in sorted(por_rf.items()):
        lineas = ["# language: es", f"# Generado desde {ruta.name}. No editar a mano: se regenera al automatizar.",
                  f"Característica: {rf} · {titulos.get(rf, '')}".rstrip(" ·"), ""]
        for c in cs:
            pasos, esperado = testsuite.separar_gherkin(c["gherkin"])
            tag = c["caso"].replace("-", "_")
            lineas.append(f"  @{tag} @{rf.replace('-', '_')}")
            lineas.append(f"  Escenario: {c['escenario']}")
            if esperado:
                lineas += [f"    # Resultado esperado: {l}" for l in esperado.splitlines() if l.strip()]
            todos_ok = bool(pasos)
            for palabra, texto in pasos:
                lineas.append(f"    {palabra} {texto}")
                for n in DATO_RX.findall(texto):
                    usados_datos.add(n)
                    uso["datos"].setdefault(n, set()).add(c["caso"])
                for n in CONSULTA_RX.findall(texto):
                    usados_sql.add(n)
                    uso["consultas"].setdefault(n, set()).add(c["caso"])
                patron = _coincide(texto, compilados)
                clave = patron or plantilla(texto)
                inv = inventario.setdefault(clave, {"tipo": palabra, "ejemplo": texto, "casos": [],
                                                    "existe": bool(patron)})
                if c["caso"] not in inv["casos"]:
                    inv["casos"].append(c["caso"])
                todos_ok &= bool(patron)
            automatizado[c["caso"]] = "Si" if todos_ok else "No"
            lineas.append("")
        (fdir / f"{rf}.feature").write_text("\n".join(lineas), encoding="utf-8")

    # ---------------- datos y consultas (no se sobreescriben los que ya existen)
    pend_datos = _escribir_datos(p, usados_datos, definiciones["datos"])
    pend_sql = _escribir_sql(p, usados_sql, definiciones["consultas"])

    # ---------------- tests/ (puente pytest-bdd)
    _escribir_tests(p, [c["caso"] for c in casos], list(por_rf))

    # ---------------- hoja Pasos automatización + columna K
    filas = []
    orden = sorted(inventario.items(), key=lambda kv: (not kv[1]["existe"], -len(kv[1]["casos"])))
    for i, (frase, inv) in enumerate(orden, start=1):
        filas.append([i, "Dado" if inv["tipo"] == "Dado" else inv["tipo"], frase, inv["ejemplo"],
                      "Existente (reutilizado)" if inv["existe"] else "Nuevo: por programar",
                      ", ".join(inv["casos"]), len(inv["casos"])])
    testsuite.escribir_pasos(ruta, filas, automatizado)
    res = {"casos": len(casos), "automatizados": sum(v == "Si" for v in automatizado.values()),
           "pasos_total": len(inventario), "pasos_existentes": sum(i["existe"] for i in inventario.values()),
           "pasos_por_programar": [f for f, i in inventario.items() if not i["existe"]],
           "uso": {k: {n: sorted(cs) for n, cs in v.items()} for k, v in uso.items()},
           "datos_pendientes": pend_datos, "consultas_pendientes": pend_sql, "features": sorted(por_rf)}
    log(f"Automatización: {res['automatizados']}/{res['casos']} casos con todos sus pasos programados; "
        f"{res['pasos_existentes']}/{res['pasos_total']} frases existen en la biblioteca.")
    return res


def aplicar(p: Proyecto, log=print) -> dict:
    """Genera la automatización y deja el proyecto listo para ejecutar. Se llama con el lock del proyecto tomado."""
    res = generar(p, log)
    storage.subir(p.dir / "casos")
    storage.sincronizar_archivo(p.testsuite)
    p.data.update(etapa="automatizado", automatizacion=res)
    p.guardar()
    return res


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


def _escribir_tests(p: Proyecto, casos: list[str], rfs: list[str]):
    t = p.dir / "tests"
    t.mkdir(exist_ok=True)
    (t / "test_casos.py").write_text(
        '"""Generado por la app: enlaza los .feature de casos/features con pytest-bdd."""\n'
        "from pathlib import Path\n\nfrom pytest_bdd import scenarios\n\n"
        "try:  # page object propio del proyecto (opcional): proyectos/<proyecto>/pages.py\n"
        "    from pages import Pantalla  # noqa: F401\nexcept ImportError:\n    pass\n\n"
        'scenarios(str(Path(__file__).resolve().parent.parent / "casos" / "features"))\n', encoding="utf-8")
    marcas = "\n".join(f"    {c.replace('-', '_')}: caso {c}" for c in casos)
    marcas += "\n" + "\n".join(f"    {r.replace('-', '_')}: requerimiento {r}" for r in rfs)
    ejemplo = p.dir / "pages.py.ejemplo"
    if not ejemplo.exists() and not (p.dir / "pages.py").exists():
        ejemplo.write_text(PAGES_EJEMPLO, encoding="utf-8")
    (t / "pytest.ini").write_text(
        "[pytest]\npython_files = test_*.py\naddopts = -v --tb=short\nmarkers =\n" + marcas + "\n",
        encoding="utf-8")


PAGES_EJEMPLO = '''"""Selectores propios del proyecto (opcional).

La biblioteca común ubica los elementos por su etiqueta visible y el texto de los botones.
Si una pantalla no se deja ubicar así (lo verás en la captura o el trace del paso que falla),
renombra este archivo a pages.py y sobrescribe solo el método que necesites.
"""
from qa_core.ui import Pantalla as Base


class Pantalla(Base):
    # Ejemplo: un campo sin etiqueta asociada que se ubica por su id
    # def campo(self, campo):
    #     if campo == "Código de ruta":
    #         return self.page.locator("#txtCodRuta")
    #     return super().campo(campo)

    # Ejemplo: una grilla con selector propio
    # VENTANA = ".modal.show, .ui-dialog:visible"
    pass
'''

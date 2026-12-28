"""Versiones de la documentación de un proyecto (v1, v2…).

La versión actual vive en la raíz de Documento, Observaciones y TestSuit; las anteriores quedan completas en
sus subcarpetas v1, v2… La nueva versión parte de la testsuite vigente: solo cambian los casos afectados.
"""
from __future__ import annotations

import copy
import difflib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from app import anexos, prompts, storage, testsuite
from app.estado import Proyecto, lock

CARPETAS = ("Documento", "Observaciones", "TestSuit")
_NO_ARCHIVAR = re.compile(r"^(v\d+|historial|_quitados|~.*)$")


def numero(p: Proyecto) -> int:
    return int(p.data.get("version") or 1)


def comparando(p: Proyecto) -> bool:
    """Hay una versión nueva en preparación (la anterior todavía se puede recuperar)."""
    return bool(p.data.get("previo"))


# ------------------------------------------------------------------ archivar y recuperar
def _contenido(carpeta: Path) -> list[Path]:
    return [f for f in carpeta.iterdir() if not _NO_ARCHIVAR.match(f.name)] if carpeta.exists() else []


def _copiar(origen: Path, destino: Path):
    if origen.is_dir():
        shutil.copytree(origen, destino, dirs_exist_ok=True, ignore=shutil.ignore_patterns("_quitados"))
    else:
        shutil.copy2(origen, destino)


def _borrar(f: Path):
    shutil.rmtree(f) if f.is_dir() else f.unlink()


def abrir(p: Proyecto, analista: str):
    """Guarda completa la versión actual en v<n>/ y deja anotado cómo volver a ella."""
    n = numero(p)
    with lock(p.slug):
        for c in CARPETAS:
            destino = p.dir / c / f"v{n}"
            if destino.exists():     # resto de un intento anterior
                shutil.rmtree(destino)
            destino.mkdir(parents=True)
            for f in _contenido(p.dir / c):
                _copiar(f, destino / f.name)
            storage.subir(destino)
        d = p.data
        previo = copy.deepcopy({k: v for k, v in d.items() if k not in ("ejecuciones", "previo")})
        d["versiones"] = (d.get("versiones") or []) + [{
            "n": n, "dft": d.get("dft", ""), "testsuite": d.get("testsuite", ""),
            "anexos": len(anexos.lista(p)), "aprobacion": d.get("aprobacion"),
            "fecha": d.get("version_fecha") or _fecha(d.get("creado", "")),
            "analista": d.get("version_por") or d.get("creado_por", "")}]
        d["previo"] = previo
        d["nueva_por"] = analista
        p.guardar()


def cancelar(p: Proyecto):
    """Descarta la versión en preparación y restaura la anterior tal como estaba."""
    n = numero(p)
    with lock(p.slug):
        for c in ("Documento", "Observaciones"):   # la testsuite no se toca hasta terminar la comparación
            origen = p.dir / c / f"v{n}"
            for f in _contenido(p.dir / c):
                for x in _contenido(f) if f.name == "Anexos" else [f]:   # Anexos/_quitados se conserva
                    _borrar(x)
            for f in origen.iterdir():
                _copiar(f, p.dir / c / f.name)
        for c in CARPETAS:
            shutil.rmtree(p.dir / c / f"v{n}", ignore_errors=True)
        p.data = p.data.pop("previo") | {"ejecuciones": p.data.get("ejecuciones", [])}
        p.guardar()


def _fecha(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y")
    except ValueError:
        return ""


# ------------------------------------------------------------------ qué cambió
def _normal(md: str) -> list[str]:
    md = re.sub(r"(media/)[^)\s\"]+", r"\1imagen", md)   # Word renumera las imágenes al guardar
    return [re.sub(r"\s+", " ", l).strip() for l in md.splitlines() if l.strip()]


def diferencias(p: Proyecto, md: str) -> str:
    """Texto con los cambios de la documentación frente a la versión anterior."""
    n, previo = numero(p), p.data["previo"]
    anterior = p.dir / "Documento" / f"v{n}" / (previo.get("md") or "-")
    partes = []
    if not anterior.exists():
        partes.append("No hay DFT de la versión anterior: compara el DFT actual con los casos vigentes.")
    else:
        dif = list(difflib.unified_diff(_normal(anterior.read_text(encoding="utf-8")), _normal(md),
                                        f"DFT v{n}", f"DFT v{n + 1}", lineterm="", n=2))
        partes.append("\n".join(dif) if dif else "El texto del DFT no cambió.")
    antes = {a["id"]: a["nombre"] for a in previo.get("anexos") or []}
    ahora = {a["id"]: a["nombre"] for a in anexos.lista(p)}
    partes += [f"Anexo nuevo: {v}" for k, v in ahora.items() if k not in antes]
    partes += [f"Anexo retirado: {v}" for k, v in antes.items() if k not in ahora]
    return "\n".join(partes)


def suite_texto(p: Proyecto, rf: str | None = None) -> str:
    """Casos vigentes (los del Excel) con las definiciones de los datos y consultas que usan."""
    defs = {c.get("id"): c for c in _analisis(p)["casos"]}
    partes = []
    for c in testsuite.leer_casos(p.testsuite):
        if rf is not None and _num(c["rf"]) != _num(rf):
            continue
        usa = {k: defs.get(c["caso"], {}).get(k) for k in ("datos", "consultas")}
        usa = {k: v for k, v in usa.items() if v}
        partes.append(f"### {c['caso']} · {c['escenario']}\nReferencias: {c['referencias']} · Criticidad: {c['criticidad']}\n"
                      f"{c['gherkin']}" + (f"\nDefiniciones: {json.dumps(usa, ensure_ascii=False)}" if usa else ""))
    return "\n\n".join(partes) or "(sin casos)"


def _analisis(p: Proyecto) -> dict:
    if p.analisis_json.exists():
        return json.loads(p.analisis_json.read_text(encoding="utf-8"))
    return {"casos": [], "analisis": {}, "combos": {}}   # testsuite importada


# ------------------------------------------------------------------ aplicar los cambios
def _num(rf: str) -> int:
    m = re.search(r"\d+", str(rf))
    return int(m.group()) if m else 0


def revisar(p: Proyecto, res: dict) -> list[str]:
    """Problemas del resultado de la comparación (vacío = OK)."""
    faltan = [k for k in ("analisis", "modificados", "nuevos", "retirados") if k not in res]
    if faltan:
        return [f"faltan las claves {', '.join(faltan)}. Usa el paquete de esta versión, no el de la anterior"]
    vigentes, vistos, errores = {c["caso"] for c in testsuite.leer_casos(p.testsuite)}, set(), []
    for c in res["modificados"] + res["retirados"]:
        if c["id"] not in vigentes:
            errores.append(f"el caso {c['id']} no existe en la testsuite actual")
        if c["id"] in vistos:
            errores.append(f"el caso {c['id']} aparece dos veces")
        vistos.add(c["id"])
    for tipo, extra in (("modificados", []), ("nuevos", ["rf"])):
        for i, c in enumerate(res[tipo], start=1):
            faltan = [k for k in [*prompts.CASO["required"], "motivo", *extra] if k not in c]
            if faltan:
                errores.append(f"{c.get('id') or f'caso nuevo {i}'}: falta {', '.join(faltan)}")
            elif not c["pasos"] or (extra and not _num(c["rf"])):
                errores.append(f"{c.get('id') or f'caso nuevo {i}'}: no tiene pasos o su RF no es válido")
    return errores


def _escenario(t: str) -> str:
    t = t.strip()
    return t if t.lower().startswith("validar") else "Validar " + t[:1].lower() + t[1:]


def _contenido_def(tipo: str, d: dict):
    if tipo == "datos":
        return {x["campo"]: x["valor"] for x in d["campos"]}
    return [re.sub(r"\s+", " ", str(d.get(k, ""))).strip(" ;") for k in ("esquema", "sql", "esperado")]


def _separar_nombres(caso: dict, defs: dict, n: int):
    """Si el caso redefine un dato o consulta ya existente, recibe nombre propio: los demás casos no cambian."""
    for tipo in ("datos", "consultas"):
        for d in caso.get(tipo, []):
            propio = _contenido_def(tipo, d)
            previa = defs[tipo].get(d["nombre"])
            if previa is not None and _contenido_def(tipo, previa) != propio:
                base = f"{re.sub(r'_v[0-9]+$', '', d['nombre'])}_v{n}"
                nuevo, i = base, 2
                while nuevo in defs[tipo] and _contenido_def(tipo, defs[tipo][nuevo]) != propio:
                    nuevo, i = f"{base}_{i}", i + 1
                for paso in caso["pasos"]:
                    paso["texto"] = paso["texto"].replace(f'"{d["nombre"]}"', f'"{nuevo}"')
                d["nombre"] = nuevo
            defs[tipo].setdefault(d["nombre"], d)


def aplicar(p: Proyecto, res: dict, combos: dict) -> dict:
    """Actualiza la testsuite vigente y devuelve el resumen de cambios de la versión."""
    errores = revisar(p, res)
    if errores:
        raise ValueError("; ".join(errores[:10]))
    n = numero(p) + 1
    anterior = _analisis(p)
    vigentes = {c["caso"]: c for c in testsuite.leer_casos(p.testsuite)}
    defs = {"datos": {}, "consultas": {}}
    for c in anterior["casos"]:
        for tipo in defs:
            for d in c.get(tipo, []):
                defs[tipo].setdefault(d["nombre"], d)

    siguiente = max([int(m.group(1)) for i in [*vigentes, *testsuite.ids_retirados(p.testsuite)]
                     if (m := re.search(r"-(\d+)$", str(i)))], default=0) + 1
    items = []
    for c in res["modificados"] + res["nuevos"]:
        c["escenario"] = _escenario(c["escenario"])
        _separar_nombres(c, defs, n)
    for c in res["modificados"]:
        items.append({"caso": c["id"], "tipo": "modificado", "motivo": c["motivo"], "escenario": c["escenario"],
                      "estado_anterior": vigentes[c["id"]]["estado"]})
    for c in sorted(res["nuevos"], key=lambda x: _num(x["rf"])):
        c["id"] = f"CP{_num(c['rf']):02d}-{siguiente:02d}"
        siguiente += 1
        items.append({"caso": c["id"], "tipo": "nuevo", "motivo": c["motivo"],
                      "escenario": c["escenario"], "estado_anterior": ""})
    for c in res["retirados"]:
        items.append({"caso": c["id"], "tipo": "retirar", "motivo": c["motivo"], "escenario": vigentes[c["id"]]["escenario"],
                      "estado_anterior": vigentes[c["id"]]["estado"], "decision": ""})

    testsuite.aplicar_version(p.testsuite, n, res, combos, items)

    cambiados = {c["id"]: c for c in res["modificados"]}
    casos = [cambiados.pop(c.get("id"), c) for c in anterior["casos"]] + list(cambiados.values()) + res["nuevos"]
    analisis, previo = dict(res["analisis"]), anterior["analisis"]
    analisis["observaciones"] = previo.get("observaciones", []) + analisis["observaciones"]
    con_factores = {f["rf"] for f in analisis["factores"]}
    analisis["factores"] = [f for f in previo.get("factores", []) if f["rf"] not in con_factores] + analisis["factores"]
    p.analisis_json.write_text(json.dumps({"analisis": analisis, "casos": casos,
                                           "combos": anterior.get("combos", {}) | combos}, ensure_ascii=False, indent=1),
                               encoding="utf-8")
    storage.sincronizar_archivo(p.analisis_json)
    storage.sincronizar_archivo(p.testsuite)
    p.data["cambios"] = {"version": n, "items": items, "sin_cambios": len(vigentes) - len(res["modificados"]) - len(res["retirados"])}
    p.data.update(version=n, version_fecha=testsuite.hoy(), version_por=p.data.pop("nueva_por", ""),
                  etapa="generado", aprobacion=None)
    p.data.pop("previo", None)
    p.guardar()
    return p.data["cambios"]


def por_decidir(p: Proyecto) -> list[str]:
    return [i["caso"] for i in (p.data.get("cambios") or {}).get("items", [])
            if i["tipo"] == "retirar" and not i.get("decision")]


def decidir(p: Proyecto, caso: str, accion: str, analista: str):
    """El analista confirma si un caso que ya no aplica se retira o se mantiene."""
    if caso not in por_decidir(p):
        raise ValueError(f"{caso} no está pendiente de decisión")
    with lock(p.slug):
        item = next(i for i in p.data["cambios"]["items"] if i["caso"] == caso and i["tipo"] == "retirar")
        testsuite.decidir_retiro(p.testsuite, caso, accion == "retirar", p.data["cambios"]["version"], item["motivo"], analista)
        storage.sincronizar_archivo(p.testsuite)
        item.update(decidido_por=analista, decidido=testsuite.hoy())
        item["decision"] = accion
        p.guardar()

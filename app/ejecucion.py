"""Cola de ejecuciones y actualización de la testsuite caso a caso.

Modo principal: runner local (PC del analista con VPN) que toma el trabajo del servidor.
Modo opcional: el servidor ejecuta (QA_EJECUCION_SERVIDOR=1) si tiene red hacia la aplicación.
"""
from __future__ import annotations

import io
import re
import json
import os
import shutil
import threading
import time
import uuid
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from app import storage, testsuite
from app.estado import Proyecto, WORKSPACE, analista_actual, hoy, lock

CREDENCIALES_SOLO_RUNNER = os.getenv("QA_CREDENCIALES_SOLO_RUNNER", "0") == "1"
SERVIDOR_EJECUTA = os.getenv("QA_EJECUCION_SERVIDOR", "0") == "1" and not CREDENCIALES_SOLO_RUNNER
TRABAJOS: dict[str, dict] = {}
_CRED_RAM: dict[str, dict] = {}       # credenciales solo en memoria (modo servidor), se borran al terminar
_tlock = threading.Lock()
ACTIVOS = ("en_cola", "tomado", "corriendo")
SIN_CONTACTO_S = 30                   # sin noticias del runner por este tiempo: se da por cerrado
_CONTACTO: dict[str, float] = {}      # última vez que el runner consultó las órdenes de cada trabajo
ARCHIVO = WORKSPACE / "_ejecuciones.json"


def _persistir():
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    # Las credenciales NO se persisten en disco: se excluyen de la copia.
    datos = {k: {kk: vv for kk, vv in v.items() if kk not in ("log", "credenciales")}
                | {"log": v.get("log", [])[-300:]}
             for k, v in list(TRABAJOS.items())[-200:]}
    ARCHIVO.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    storage.sincronizar_archivo(ARCHIVO)


def cargar():
    if not ARCHIVO.exists():
        storage.bajar(ARCHIVO)
    if ARCHIVO.exists():
        TRABAJOS.update(json.loads(ARCHIVO.read_text(encoding="utf-8")))
        for t in TRABAJOS.values():   # trabajos que quedaron a medias al reiniciar
            if t["estado"] in ("corriendo", "tomado") or (
                t["estado"] == "en_cola" and t.get("motor_automatizacion") != "playwright-ts"
            ):
                t["estado"] = "interrumpido"
                t.get("log", []).append("Vuelve a solicitar la ejecución con el runner de Playwright Test.")


def crear(p: Proyecto, casos: list[str], analista: str, video: bool, demo: bool,
          credenciales: dict | None, *, visible: bool = False, equipo_local: bool = False) -> dict:
    servidor = equipo_local or (SERVIDOR_EJECUTA and not visible)
    modo = "servidor" if servidor and (credenciales is not None or demo) else "runner"
    t = {"id": uuid.uuid4().hex[:10], "slug": p.slug, "proyecto": p.data["nombre"], "casos": casos,
         "analista": analista, "video": video, "demo": demo, "visible": visible, "modo": modo, "estado": "en_cola",
         "creado": datetime.now().isoformat(timespec="seconds"), "tomado_por": "", "resultados": {},
         "resumen": {}, "log": [], "fecha_dir": datetime.now().strftime("%Y-%m-%d_%H%M"), "reporte": "",
         # credenciales viajan en el trabajo para que el runner las reciba al tomarlo.
         # _persistir() las excluye del disco; viven solo en memoria mientras el trabajo está en cola.
         "credenciales": credenciales,
         "motor_automatizacion": "playwright-ts"}
    with _tlock:
        TRABAJOS[t["id"]] = t
        _persistir()
    if modo == "servidor":
        _CRED_RAM[t["id"]] = credenciales or {}
        threading.Thread(target=_ejecutar_en_servidor, args=(t["id"],), daemon=True).start()
    return t


def siguiente_para(analista: str, runner: str, *, playwright_ts: bool = False) -> dict | None:
    if not playwright_ts:
        return None
    with _tlock:
        pend = [t for t in TRABAJOS.values() if t["estado"] == "en_cola" and t["modo"] == "runner"
                and t.get("motor_automatizacion") == "playwright-ts"
                and analista_actual(t["analista"]) == analista_actual(analista) and t.get("orden") != "pausar"]
        if not pend:
            return None
        t = sorted(pend, key=lambda x: x["creado"])[0]
        t.update(estado="tomado", tomado_por=runner)
        _CONTACTO.pop(t["id"], None)
        _persistir()
        # Se devuelve una copia con las credenciales incluidas (no se persisten).
        return {**t, "credenciales": t.get("credenciales") or {}}


def log(tid: str, linea: str):
    t = TRABAJOS.get(tid)
    if t is not None:
        t.setdefault("log", []).append(linea)
        if len(t["log"]) > 2000:
            del t["log"][:500]


# ------------------------------------------------------------------ pausar, continuar y detener
class ControlError(ValueError):
    pass


def ordenar(tid: str, accion: str) -> dict:
    """Orden desde la web. La pausa se aplica al terminar el caso en curso; detener es inmediato."""
    with _tlock:
        t = TRABAJOS[tid]
        if t["estado"] not in ACTIVOS or t.get("orden") == "detener":
            raise ControlError("La ejecución ya terminó o se está deteniendo")
        if t["estado"] != "en_cola" and t["modo"] == "runner" and tid not in _CONTACTO:
            raise ControlError("El runner abierto todavía no responde a los controles. Espera unos segundos; "
                               "si continúa igual, presiona Ctrl+C en su ventana y vuelve a iniciarlo.")
        t["orden"] = {"pausar": "pausar", "continuar": "", "detener": "detener"}[accion]
        sin_runner = t["estado"] == "en_cola" or (
            t["modo"] == "runner" and time.monotonic() - _CONTACTO.get(tid, 0) > SIN_CONTACTO_S)
        if accion == "detener" and sin_runner:
            t.update(estado="detenido", en_pausa=False, fin=datetime.now().isoformat(timespec="seconds"))
            t.pop("credenciales", None)
        _persistir()
        return t


def en_curso(slug: str) -> bool:
    return any(t["slug"] == slug and t["estado"] in ("tomado", "corriendo") for t in TRABAJOS.values())


def automatizacion_en_uso(slug: str) -> bool:
    with _tlock:
        return any(t["slug"] == slug and t["estado"] in ACTIVOS for t in TRABAJOS.values())


def olvidar(slug: str):
    """Quita las ejecuciones de un proyecto eliminado, incluidas las que esperaban un runner."""
    with _tlock:
        for tid in [k for k, t in TRABAJOS.items() if t["slug"] == slug]:
            del TRABAJOS[tid]
        _persistir()


def orden_para_runner(tid: str, en_pausa: bool) -> str:
    t = TRABAJOS[tid]
    _CONTACTO[tid] = time.monotonic()
    t["en_pausa"] = en_pausa
    if t["estado"] == "detenido":
        return "detener"
    if t["estado"] == "tomado":
        t["estado"] = "corriendo"
    return t.get("orden", "")


# ------------------------------------------------------------------ resultados
def aplicar_resultado(tid: str, r: dict):
    """Actualiza la testsuite apenas llega el resultado de un caso (no en modo demo)."""
    t = TRABAJOS[tid]
    if t["estado"] != "detenido":
        t["estado"] = "corriendo"
    t["resultados"][r["caso"]] = r
    if t["demo"]:
        return
    p = Proyecto(t["slug"])
    # Las evidencias se copian a la carpeta del proyecto al terminar la corrida (guardar_evidencias)
    evid_rel = str(carpeta_caso(p.dir, r["caso"], t["fecha_dir"])) + "\\"
    capturas = [Path(e).name for e in r.get("evidencias", []) if e.endswith(".png")]
    pasos_txt = "\n".join(("✓ " if x["ok"] else "✗ ") + x["texto"] for x in r.get("pasos", []))
    quien, estado = t["analista"], testsuite.estado_actual(r["estado"])   # el runner envía PASS / FAIL / BLOQUEADO
    if r["estado"] == "BLOQUEADO":   # conserva su estado: solo el analista decide si pasa a Blocked
        cambios = {"+obs": testsuite.linea_obs(f"No ejecutado por bloqueo de ambiente o datos ({quien}): {r['causa']}",
                                               "Ejecución automatizada")}
    else:
        cambios = {
            "Estado": estado, "Fecha inicio real": r["inicio"][:10], "Fecha fin real": r["fin"][:10],
            "Pasos ejecutados": pasos_txt,
            "Resultado real / causa": ("Todos los pasos cumplieron el resultado esperado." if r["estado"] == "PASS"
                                       else f"Causa: {r['causa']}"),
            "Evidencia marcada": evid_rel + (capturas[-1] if capturas else ""),
            "+obs": testsuite.linea_obs(f"{estado} ({quien})" + (f" – {r['causa']}" if r["estado"] == "FAIL" else ""),
                                        "Ejecución automatizada"),
        }
    with lock(p.slug):
        try:
            previo = next((c["estado"] for c in testsuite.leer_casos(p.testsuite) if c["caso"] == r["caso"]), "")
            if previo in testsuite.DEL_ANALISTA:   # lo marcó durante la ejecución
                cambios.pop("Estado", None)
            testsuite.modificar(p.testsuite, {r["caso"]: cambios}, respaldo=False)
            storage.sincronizar_archivo(p.testsuite)
            if "Estado" in cambios and re.fullmatch(r"CP\d+-\d+", r["caso"], re.I) and r["caso"] in t["casos"]:
                try:
                    from qa_core import documentacion
                    if r["estado"] == "PASS":
                        documentacion.generar_caso(p.dir, r["caso"], "PASS", r.get("pasos", []))
                    elif r["estado"] == "FAIL":
                        documentacion.eliminar_caso(p.dir, r["caso"])
                except Exception as exc:
                    log(tid, f"No se pudo actualizar la ficha Word de {r['caso']}: {exc}")
        except testsuite.ExcelAbierto as e:
            log(tid, f"AVISO: {e} (resultado de {r['caso']})")


def rf_de(caso: str) -> str:
    m = re.match(r"CP(\d+)", str(caso), re.I)
    return f"RF-{m.group(1)}" if m else "Otros"


def carpeta_caso(proyecto_dir: Path, caso: str, fecha_dir: str) -> Path:
    """Evidencias/<caso>/ (sin fecha, sin RF)."""
    return proyecto_dir / "Evidencias" / caso


def guardar_evidencias(tid: str, archivo: BinaryIO):
    """Guarda en el disco de la app las evidencias de los casos seleccionados."""
    t = TRABAJOS[tid]
    p = Proyecto(t["slug"])
    raiz = (p.dir / "Evidencias").resolve()
    reportes_dir = raiz / "_reportes" / t["fecha_dir"]
    casos = set(t["casos"])
    reportes = []
    with zipfile.ZipFile(archivo) as z:
        for item in z.infolist():
            ruta = PurePosixPath(item.filename)
            if item.is_dir() or ruta.is_absolute() or any(
                parte == ".." or "\\" in parte or ":" in parte for parte in ruta.parts
            ):
                continue
            if len(ruta.parts) == 1 and re.fullmatch(r"(?:reporte_[\w-]+\.html|resultados_[\w-]+\.jsonl)", ruta.name):
                destino = reportes_dir / ruta.name
            elif len(ruta.parts) >= 2 and ruta.parts[0] in casos:
                destino = raiz.joinpath(*ruta.parts)
            else:
                continue
            if not destino.resolve().is_relative_to(raiz):
                continue
            destino.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as origen, destino.open("wb") as salida:
                shutil.copyfileobj(origen, salida)
            if destino.parent == reportes_dir and destino.suffix == ".html":
                reportes.append(destino.relative_to(p.dir.resolve()).as_posix())
    if reportes:
        t["reporte"] = sorted(reportes)[-1]


def finalizar(tid: str, resumen: dict):
    t = TRABAJOS[tid]
    for k in ("evidencias_local", "reporte_local"):
        if resumen.get(k):
            t[k] = str(resumen.pop(k))[:300]
    estado_final = "detenido" if resumen.get("detenido") else "error" if resumen.get("error") else "terminado"
    t.update(estado=estado_final, en_pausa=False, resumen=resumen, fin=datetime.now().isoformat(timespec="seconds"))
    _CRED_RAM.pop(tid, None)
    t.pop("credenciales", None)  # ya no se necesitan
    p = Proyecto(t["slug"])
    with lock(p.slug):
        p.recargar()
        p.data.setdefault("ejecuciones", []).append(
            {"id": tid, "fecha": t["fin"], "analista": t["analista"], "casos": len(t["casos"]),
             "demo": t["demo"], "resumen": {k: resumen.get(k, 0) for k in ("PASS", "FAIL", "BLOQUEADO")},
             "reporte": t["reporte"]})
        p.guardar()
        storage.sincronizar_archivo(p.archivo)
    if not t["demo"]:
        _defectos(p, t)
    with _tlock:
        _persistir()
    storage.sincronizar_archivo(ARCHIVO)


def _defectos(p: Proyecto, t: dict):
    fallas = [r for r in t["resultados"].values() if r["estado"] == "FAIL"]
    if not fallas:
        return
    casos = {c["caso"]: c for c in testsuite.leer_casos(p.testsuite)}
    f = p.dir / "Observaciones" / f"defectos_{datetime.now():%Y%m%d}.md"
    nuevo = not f.exists()
    with open(f, "a", encoding="utf-8") as out:
        if nuevo:
            out.write(f"# Defectos para registrar · {p.data.get('codigo') or p.data['nombre']}\n\n"
                      "Generado desde los casos en Failed. Tras la corrección, re-ejecutar el caso (regresión).\n\n")
        for r in fallas:
            c = casos.get(r["caso"], {})
            out.write(f"## {r['caso']} · {c.get('escenario', '')}\n\n"
                      f"- Fecha: {hoy()} · Analista: {t['analista']} · Criticidad: {c.get('criticidad', '')}\n"
                      f"- Requisito: {c.get('referencias', '')}\n- Resultado obtenido: {r['causa']}\n"
                      f"- Evidencias: Evidencias/{r['caso']}/\n\n"
                      "Pasos para reproducir:\n\n```\n" + "\n".join(x["texto"] for x in r.get("pasos", [])) + "\n```\n\n")
    storage.sincronizar_archivo(f)


# ------------------------------------------------------------------ paquete para el runner
def paquete(p: Proyecto) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for sub in ("casos/playwright", "casos/datos", "casos/sql"):
            for f in (p.dir / sub).rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts:
                    z.write(f, f.relative_to(p.dir))
        for extra in ("mapa_pagina.json", "casos/conocimiento.json"):
            if (p.dir / extra).exists():
                z.write(p.dir / extra, extra)
        # Incluir qa_core para que el runner no dependa de tenerlo instalado
        qa_core_dir = Path(__file__).resolve().parent.parent / "qa_core"
        if qa_core_dir.exists():
            for f in qa_core_dir.rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts:
                    z.write(f, f.relative_to(qa_core_dir.parent))
    return buf.getvalue()


def _ejecutar_en_servidor(tid: str):
    from runner import nucleo
    t = TRABAJOS[tid]
    p = Proyecto(t["slug"])
    cred = _CRED_RAM.get(tid, {})
    t["estado"] = "corriendo"
    evid = p.dir / "Evidencias" if not t["demo"] else p.dir / "Evidencias" / "_demo"
    env = {"VIDEO_MODE": "on" if t["video"] else "off", "TRACE_MODE": "retain-on-failure",
           "QA_ID_EJECUCION": tid}
    if t.get("visible"):
        env.update(HEADLESS="0", BROWSER_CHANNEL="", QA_SLOW_MO="110")
    if not t["demo"]:
        env.update(cred)
    else:
        env["BASE_URL"] = ""
    try:
        resumen = nucleo.ejecutar(p.dir, t["casos"], evid, env, lambda r: aplicar_resultado(tid, r),
                                  lambda l: log(tid, l), control=lambda en_pausa: orden_para_runner(tid, en_pausa))
        if resumen.get("reporte"):
            t["reporte"] = str(Path(resumen["reporte"]).relative_to(p.dir)).replace("\\", "/")
        finalizar(tid, resumen)
    except Exception as e:  # noqa: BLE001
        log(tid, f"ERROR: {e}")
        t["estado"] = "error"
        _CRED_RAM.pop(tid, None)
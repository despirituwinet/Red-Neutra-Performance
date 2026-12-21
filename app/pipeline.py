"""Proceso DFT -> testsuite (pasos 0 a 5 del flujo), en segundo plano y con progreso."""
from __future__ import annotations

import json
import re
import threading
import traceback
from datetime import datetime
from pathlib import Path

from app import automatizacion, dft, ia, ia_config, pairwise, storage, testsuite
from app.estado import Proyecto, analistas

ETAPAS = ["Crear carpetas", "Guardar DFT", "Convertir a .md", "Analizar observaciones",
          "Pairwise", "Generar casos", "Crear testsuite"]
PROGRESO: dict[str, dict] = {}


def progreso(slug: str) -> dict:
    return PROGRESO.get(slug) or {"estado": "sin_proceso", "etapa": -1, "etapas": ETAPAS, "log": []}


class _Prog:
    def __init__(self, p: Proyecto):
        self.p = p
        self.d = PROGRESO[p.slug] = {"estado": "corriendo", "etapa": 0, "etapas": ETAPAS, "log": [],
                                     "error": "", "inicio": datetime.now().isoformat(timespec="seconds")}

    def log(self, msg: str):
        linea = f"{datetime.now():%H:%M:%S} {msg}"
        self.d["log"].append(linea)
        log_path = self.p.dir / "Observaciones" / "proceso.log"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
        storage.sincronizar_archivo(log_path)

    def etapa(self, i: int, msg: str | None = None):
        self.d["etapa"] = i
        self.log(msg or ETAPAS[i])


def iniciar(p: Proyecto, archivo: Path):
    threading.Thread(target=_procesar, args=(p, archivo), daemon=True).start()


def _procesar(p: Proyecto, archivo: Path):
    pr = _Prog(p)
    try:
        pr.etapa(0, "Carpetas Documento, Evidencias, Observaciones y TestSuit listas")
        pr.etapa(1, f"DFT guardado en Documento/{archivo.name}")
        pr.etapa(2, "Convirtiendo a Markdown…")
        md_path = dft.a_markdown(archivo, p.dir / "Documento")
        md = md_path.read_text(encoding="utf-8")
        p.data["md"] = md_path.name
        p.guardar()
        storage.sincronizar_archivo(md_path)
        pr.log(f"Markdown generado: {md_path.name} ({len(md):,} caracteres)")

        cfg_ia = ia_config.cargar()
        ok, motivo = ia.disponible(cfg_ia)
        if not ok:
            cat = [c["patron"] for c in automatizacion.catalogo()]
            paquete = p.dir / "Observaciones" / "paquete_analisis_IA.md"
            paquete.write_text(ia.paquete_manual(md, cat), encoding="utf-8")
            p.data.update(etapa="esperando_manual", ia_modo="manual")
            p.guardar()
            storage.sincronizar_archivo(paquete)
            pr.log(motivo)
            pr.log("Descarga el paquete, procésalo con Claude y sube el JSON resultante.")
            pr.d["estado"] = "manual"
            return

        p.data["ia_modo"] = "api"
        nombre_ia = ia_config.PROVEEDORES[cfg_ia["proveedor"]]["nombre"]
        pr.etapa(3, f"Analizando el DFT con {nombre_ia} · {cfg_ia['modelo']}…")
        analisis = ia.analizar(md, pr.log, cfg=cfg_ia)
        pr.log(f"{len(analisis['requerimientos'])} RF · {len(analisis['observaciones'])} observaciones del DFT")

        pr.etapa(4, "Calculando combinaciones Pairwise por RF…")
        combos = _combos(analisis, pr.log)

        pr.etapa(5, "Generando casos de prueba (verbo Validar, Gherkin en español)…")
        cat = [c["patron"] for c in automatizacion.catalogo()]
        casos = []
        for req in analisis["requerimientos"]:
            obs = [o for o in analisis["observaciones"] if o["rf"] == req["rf"]]
            cs = ia.generar_casos(md, req, combos.get(req["rf"], []), obs, cat, pr.log, cfg=cfg_ia)
            for c in cs:
                c["rf"] = req["rf"]
            casos += cs
            pr.log(f"{req['rf']}: {len(cs)} casos")
        _finalizar(p, pr, analisis, casos, combos)
    except Exception as e:  # noqa: BLE001
        pr.d.update(estado="error", error=str(e))
        pr.log(f"ERROR: {e}")
        log_path = p.dir / "Observaciones" / "proceso.log"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        storage.sincronizar_archivo(log_path)
        p.data["etapa"] = "error"
        p.guardar()


def importar_manual(p: Proyecto, data: dict):
    """JSON del modo manual: {analisis, casos[]} (esquema prompts.ESQUEMA_MANUAL)."""
    if "analisis" not in data or "casos" not in data:
        raise ValueError("El JSON debe tener las claves 'analisis' y 'casos'")
    pr = _Prog(p)
    pr.d["etapa"] = 3
    pr.log("Análisis importado (modo manual)")
    analisis = data["analisis"]
    pr.etapa(4, "Calculando combinaciones Pairwise por RF…")
    combos = _combos(analisis, pr.log)
    pr.etapa(5, f"{len(data['casos'])} casos importados")
    _finalizar(p, pr, analisis, data["casos"], combos)


def _combos(analisis: dict, log) -> dict[str, list[dict]]:
    combos = {}
    for f in analisis["factores"]:
        filas = pairwise.combinaciones(f["parametros"])
        combos[f["rf"]] = filas
        log(f"{f['rf']}: {len(filas)} combinaciones Pairwise (de {pairwise.total_exhaustivo(f['parametros'])} posibles)")
    return combos


def _num_rf(rf: str) -> int:
    m = re.search(r"\d+", rf)
    return int(m.group()) if m else 0


def _finalizar(p: Proyecto, pr: _Prog, analisis: dict, casos: list[dict], combos: dict):
    # verbo Validar + IDs CP<rf>-<correlativo global> ordenados por RF
    casos.sort(key=lambda c: _num_rf(c["rf"]))
    for i, c in enumerate(casos, start=1):
        esc = c["escenario"].strip()
        if not esc.lower().startswith("validar"):
            esc = "Validar " + esc[:1].lower() + esc[1:]
        c["escenario"] = esc
        c["id"] = f"CP{_num_rf(c['rf']):02d}-{i:02d}"
    proyecto = analisis["proyecto"]
    p.data["codigo"] = proyecto.get("codigo") or p.data.get("codigo", "")
    p.analisis_json.write_text(json.dumps({"analisis": analisis, "casos": casos, "combos": combos},
                                          ensure_ascii=False, indent=1), encoding="utf-8")
    storage.sincronizar_archivo(p.analisis_json)
    _informe_observaciones(p, analisis)

    pr.etapa(6, "Creando la testsuite en Excel…")
    codigo = p.data["codigo"] or p.slug.upper()
    nombre = f"TESTSUIT-{codigo}{' - ' + proyecto['bloque'] if proyecto.get('bloque') else ''}.xlsx"
    nombre = re.sub(r'[\\/:*?"<>|]', "-", nombre)
    destino = p.dir / "TestSuit" / nombre
    testsuite.crear(destino, proyecto, analisis, casos, combos, analistas())
    p.data.update(testsuite=nombre, etapa="generado")
    p.guardar()
    storage.sincronizar_archivo(destino)
    pr.log(f"Testsuite lista: {nombre} · {len(casos)} casos · {len(analisis['observaciones'])} observaciones")
    pr.d.update(estado="ok", etapa=len(ETAPAS))


def _informe_observaciones(p: Proyecto, analisis: dict):
    hoy = datetime.now().strftime("%d/%m/%Y")
    lineas = [f"# Observaciones del DFT · {analisis['proyecto'].get('codigo', '')}", "",
              f"Fecha: {hoy}. Revisar con el analista funcional antes de aprobar la testsuite.", ""]
    for tipo in ("Inconsistencia", "Incongruencia", "Información incompleta"):
        obs = [o for o in analisis["observaciones"] if o["tipo"] == tipo]
        if not obs:
            continue
        lineas += [f"## {tipo} ({len(obs)})", ""]
        for o in obs:
            lineas += [f"- **{o['rf']} · {o['referencia']}** ({o['impacto']}): {o['descripcion']}",
                       f"  - Pregunta: {o['pregunta']}"]
        lineas.append("")
    f = p.dir / "Observaciones" / f"observaciones_DFT_{datetime.now():%Y%m%d}.md"
    f.write_text("\n".join(lineas), encoding="utf-8")
    storage.sincronizar_archivo(f)
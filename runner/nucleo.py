"""Ejecuta casos con Playwright Test y TypeScript y avisa cada resultado apenas termina.

Lo usan el runner local (PC del analista con VPN) y, si se habilita, el propio servidor.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from runner import playwright_ts

RAIZ = Path(__file__).resolve().parent.parent


def ejecutar(proyecto_dir: Path, casos: list[str], evidencias_dir: Path, env_extra: dict,
             on_resultado, on_log, cancelar: threading.Event | None = None, control=None) -> dict:
    """Ejecuta Playwright Test y devuelve resultados bajo el contrato del panel."""
    with TemporaryDirectory(prefix="qa-playwright-") as salida:
        return _ejecutar(proyecto_dir, casos, evidencias_dir, {**env_extra, "QA_PW_OUTPUT": salida},
                         on_resultado, on_log, cancelar, control)


def _ejecutar(proyecto_dir, casos, evidencias_dir, env_extra, on_resultado, on_log, cancelar, control):
    evidencias_dir.mkdir(parents=True, exist_ok=True)
    marca = datetime.now().strftime("%H%M%S") + "_" + uuid4().hex[:8]
    jsonl = evidencias_dir / f"resultados_{marca}.jsonl"
    reporte = evidencias_dir / f"reporte_{marca}.html"
    reporte_nativo = evidencias_dir / casos[0] / ("_playwright_" + str(env_extra.get("QA_ID_EJECUCION") or marca))
    pausa = proyecto_dir / f".pausa_{marca}"
    pausa_ok = Path(str(pausa) + ".ok")
    env = {**os.environ, **{k: str(v) for k, v in env_extra.items() if v is not None},
           "QA_PROYECTO_DIR": str(proyecto_dir), "QA_EVIDENCIAS": str(evidencias_dir),
           "QA_RESULTADOS": str(jsonl), "QA_PAUSA": str(pausa), "PYTHONIOENCODING": "utf-8",
           "PYTHONPATH": os.pathsep.join([str(RAIZ), str(proyecto_dir), os.environ.get("PYTHONPATH", "")])}
    env.update(PLAYWRIGHT_HTML_OUTPUT_DIR=str(reporte_nativo), PLAYWRIGHT_HTML_OPEN="never")
    grupo = os.name != "nt"
    cmd = playwright_ts.comando(RAIZ, proyecto_dir, casos)
    env["NODE_PATH"] = os.pathsep.join([str(RAIZ / "node_modules"), env.get("NODE_PATH", "")])
    env.update(QA_PYTHON=sys.executable, QA_MARCA=marca,
               QA_CORE_DIR=str(proyecto_dir / "qa_core" if (proyecto_dir / "qa_core").exists() else RAIZ / "qa_core"))
    on_log("Ejecutando Playwright Test · TypeScript · " + ", ".join(casos)[:200])
    proc = subprocess.Popen(cmd, cwd=str(proyecto_dir), env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                            start_new_session=grupo)
    leidos = 0
    resumen = {"PASS": 0, "FAIL": 0, "BLOQUEADO": 0}
    resultados = {}

    def revisar():
        nonlocal leidos
        if not jsonl.exists():
            return
        with jsonl.open("rb") as archivo:
            archivo.seek(leidos)
            for linea in archivo:
                if not linea.endswith(b"\n"):
                    break
                leidos += len(linea)
                if not linea.strip():
                    continue
                r = json.loads(linea)
                anterior = resultados.get(r["caso"])
                if anterior:
                    resumen[anterior["estado"]] -= 1
                resultados[r["caso"]] = r
                resumen[r["estado"]] = resumen.get(r["estado"], 0) + 1
                on_resultado(r)

    def lector():
        for linea in proc.stdout:
            for secreto in (env.get("APP_PASSWORD"), env.get("DB_PASSWORD")):
                if secreto:
                    linea = linea.replace(secreto, "[oculto]")
            on_log(linea.rstrip())
    t = threading.Thread(target=lector, daemon=True)
    t.start()
    detenido = False
    while proc.poll() is None:
        revisar()
        orden = control(pausa_ok.exists()) if control is not None else ""
        if orden == "detener" or (cancelar is not None and cancelar.is_set()):
            _terminar(proc, grupo=grupo)
            detenido = True
            on_log("Ejecución detenida por el usuario")
            break
        if orden == "pausar" and not pausa.exists():
            pausa.touch()
            on_log("Pausa solicitada: se detiene al terminar el caso en curso")
        elif orden != "pausar" and pausa.exists():
            pausa.unlink(missing_ok=True)
            on_log("Ejecución reanudada")
        time.sleep(1)
    t.join(timeout=5)
    revisar()
    pausa.unlink(missing_ok=True)
    pausa_ok.unlink(missing_ok=True)
    resumen["detenido"] = detenido
    resumen["codigo_salida"] = proc.returncode
    if resultados or detenido:
        playwright_ts.guardar_reporte(reporte, proyecto_dir, evidencias_dir, resultados, casos)
    if proc.returncode and not resultados and not detenido:
        resumen["error"] = "Playwright Test no pudo iniciar los casos. Revisa el registro de ejecución."
    resumen["reporte"] = str(reporte) if reporte.exists() else ""
    resumen["reporte_nativo"] = (reporte_nativo / "index.html").is_file()
    sin_resultado = [c for c in casos if c not in resultados]
    if sin_resultado and detenido:
        on_log(f"Sin ejecutar por la detención: {', '.join(sin_resultado)}")
    elif sin_resultado:
        on_log(f"Sin resultado (no se encontraron o no se pudieron cargar): {', '.join(sin_resultado)}")
    resumen["sin_resultado"] = sin_resultado

    return resumen


def _terminar(proc: subprocess.Popen, *, grupo: bool = False):
    """Cierra el proceso de pruebas y sus descendientes en Windows o Playwright Test."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    elif grupo:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    else:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        if grupo:
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
        proc.wait(timeout=10)

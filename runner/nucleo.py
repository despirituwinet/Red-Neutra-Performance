"""Ejecuta casos con pytest + pytest-bdd + Playwright y avisa cada resultado apenas termina.

Lo usan el runner local (PC del analista con VPN) y, si se habilita, el propio servidor.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def comando(proyecto_dir: Path, casos: list[str], reporte: Path) -> list[str]:
    marcas = " or ".join(c.replace("-", "_") for c in casos)
    cmd = [sys.executable, "-m", "pytest", str(proyecto_dir / "tests"),
           "-c", str(proyecto_dir / "tests" / "pytest.ini"), "--rootdir", str(proyecto_dir / "tests"),
           # pytest-playwright PRIMERO: así los fixtures page/context de qa_core.plugin
           # (evidencias, trace, video) lo reemplazan y evidencia se instancia.
           "-p", "playwright",
           "-p", "qa_core.plugin", "-p", "qa_core.pasos_comunes",
           "-m", marcas, f"--html={reporte}", "--self-contained-html", "-p", "no:cacheprovider",
           "--tracing=retain-on-failure",
           "--video=retain-on-failure",
           "--output", str(proyecto_dir / "test-results"),
           ]
    if (proyecto_dir / "pasos.py").exists():
        # Ojo: el primer "-m" es el de "python -m pytest"; el marcador de
        # pytest es el segundo. Insertamos el plugin antes del marcador.
        idx = cmd.index("-m", 2)
        cmd[idx:idx] = ["-p", "pasos"]
    return cmd


def ejecutar(proyecto_dir: Path, casos: list[str], evidencias_dir: Path, env_extra: dict,
             on_resultado, on_log, cancelar: threading.Event | None = None) -> dict:
    """Corre los casos; on_resultado(dict) por caso; on_log(str) por línea. Devuelve el resumen."""
    evidencias_dir.mkdir(parents=True, exist_ok=True)
    marca = datetime.now().strftime("%H%M%S")
    jsonl = evidencias_dir / f"resultados_{marca}.jsonl"
    reporte = evidencias_dir / f"reporte_{marca}.html"
    env = {**os.environ, **{k: str(v) for k, v in env_extra.items() if v is not None},
           "QA_PROYECTO_DIR": str(proyecto_dir), "QA_EVIDENCIAS": str(evidencias_dir),
           "QA_RESULTADOS": str(jsonl), "PYTHONIOENCODING": "utf-8",
           "PYTHONPATH": os.pathsep.join([str(RAIZ), str(proyecto_dir), os.environ.get("PYTHONPATH", "")])}
    cmd = comando(proyecto_dir, casos, reporte)
    on_log("Ejecutando: pytest -m \"" + cmd[cmd.index("-m", 2) + 1][:200] + "\"")
    proc = subprocess.Popen(cmd, cwd=str(proyecto_dir), env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    leidos = 0
    resumen = {"PASS": 0, "FAIL": 0, "BLOQUEADO": 0}

    def revisar():
        nonlocal leidos
        if not jsonl.exists():
            return
        lineas = jsonl.read_text(encoding="utf-8").splitlines()
        for l in lineas[leidos:]:
            if l.strip():
                r = json.loads(l)
                resumen[r["estado"]] = resumen.get(r["estado"], 0) + 1
                on_resultado(r)
        leidos = len(lineas)

    def lector():
        for linea in proc.stdout:
            on_log(linea.rstrip())
    t = threading.Thread(target=lector, daemon=True)
    t.start()
    while proc.poll() is None:
        revisar()
        if cancelar is not None and cancelar.is_set():
            proc.terminate()
            on_log("Ejecución cancelada por el usuario")
            break
        time.sleep(1)
    t.join(timeout=5)
    revisar()
    resumen["codigo_salida"] = proc.returncode
    resumen["reporte"] = str(reporte) if reporte.exists() else ""
    sin_resultado = [c for c in casos if c not in _casos_en(jsonl)]
    if sin_resultado:
        on_log(f"Sin resultado (no se encontraron o no se pudieron cargar): {', '.join(sin_resultado)}")
    resumen["sin_resultado"] = sin_resultado

    # Copiar el reporte nativo de Playwright a evidencias
    test_results = proyecto_dir / "test-results"
    if test_results.exists():
        destino = evidencias_dir / "playwright-report"
        if destino.exists():
            shutil.rmtree(destino)
        shutil.copytree(test_results, destino)
        resumen["reporte_playwright"] = str(destino)

    return resumen


def _casos_en(jsonl: Path) -> set:
    if not jsonl.exists():
        return set()
    return {json.loads(l)["caso"] for l in jsonl.read_text(encoding="utf-8").splitlines() if l.strip()}
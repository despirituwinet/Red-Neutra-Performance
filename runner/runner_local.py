"""Runner local: corre en el PC del analista (con VPN) y ejecuta lo que se pide desde la web.

Uso:
    python -m runner.runner_local --servidor http://servidor-qa:8080

Las credenciales de WincoreH y de la BD se reciben del servidor (desde el navegador)
o se leen de variables de entorno. Quedan solo en la memoria de este proceso.
"""
from __future__ import annotations

import argparse
import importlib
import io
import json
import os
import platform
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runner import nucleo  # noqa: E402

NOMBRES = {"PASS": "Passed", "FAIL": "Failed", "BLOQUEADO": "No se pudo ejecutar"}


class Servidor:
    def __init__(self, url: str, token: str):
        self.url = url.rstrip("/")
        self.h = {"X-Runner-Token": token} if token else {}

    def _req(self, metodo, ruta, cuerpo=None, tipo="application/json"):
        datos = json.dumps(cuerpo).encode() if tipo == "application/json" and cuerpo is not None else cuerpo
        r = urllib.request.Request(self.url + ruta, data=datos, method=metodo,
                                   headers={**self.h, **({"Content-Type": tipo} if datos else {})})
        with urllib.request.urlopen(r, timeout=120) as resp:
            return resp.status, resp.read()

    def get(self, ruta):
        return self._req("GET", ruta)

    def post(self, ruta, cuerpo):
        return self._req("POST", ruta, cuerpo)

    def subir(self, ruta, nombre, contenido: bytes):
        """Sube un archivo como multipart/form-data (para el ZIP de evidencias)."""
        borde = "----qa" + str(int(time.time() * 1000))
        cuerpo = (f"--{borde}\r\nContent-Disposition: form-data; name=\"archivo\"; filename=\"{nombre}\"\r\n"
                  f"Content-Type: application/zip\r\n\r\n").encode() + contenido + f"\r\n--{borde}--\r\n".encode()
        return self._req("POST", ruta, cuerpo, f"multipart/form-data; boundary={borde}")


def atender(srv: Servidor, t: dict, trabajo_dir: Path):
    tid = t["id"]
    cred = t.get("credenciales") or {}
    if not cred:
        cred = {k: os.getenv(k, "") for k in ("BASE_URL", "APP_USER", "APP_PASSWORD",
                                              "DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD") if os.getenv(k)}

    print(f"\n▶ Trabajo {tid}: {t['proyecto']} · {len(t['casos'])} casos {'(DEMO contra mock)' if t['demo'] else ''}")
    _, zbytes = srv.get(f"/api/runner/paquete/{t['slug']}")
    proyecto_dir = (trabajo_dir / t["slug"]).resolve()
    if proyecto_dir.parent != trabajo_dir.resolve():
        raise RuntimeError("Ruta de trabajo restringida al directorio del runner.")
    shutil.rmtree(proyecto_dir, ignore_errors=True)
    proyecto_dir.mkdir(parents=True)
    zipfile.ZipFile(io.BytesIO(zbytes)).extractall(proyecto_dir)
    evid = trabajo_dir / "evidencias" / t["slug"] / t["fecha_dir"]

    pendientes, lock = [], threading.Lock()

    def on_log(l):
        print("  " + l)
        with lock:
            pendientes.append(l)

    def vaciar():
        with lock:
            lote = pendientes[:]
            pendientes.clear()
        if lote:
            try:
                srv.post(f"/api/runner/{tid}/log", {"lineas": lote})
            except Exception:
                pass

    def on_resultado(r):
        vaciar()
        # al servidor viajan PASS / FAIL / BLOQUEADO; en pantalla, los nombres del Excel
        icono = {"PASS": "✓", "FAIL": "✗"}.get(r["estado"], "•")
        print(f"  {icono} {r['caso']}: {NOMBRES.get(r['estado'], r['estado'])} {r.get('causa', '')[:120]}")
        r = {**r, "evidencias": [Path(e).name for e in r.get("evidencias", [])],
             "carpeta_local": str(evid / r["caso"])}
        srv.post(f"/api/runner/{tid}/resultado", r)

    orden = {"v": ""}

    def control(en_pausa: bool) -> str:
        """Consulta si desde la web pidieron pausar, continuar o detener."""
        vaciar()
        try:
            _, cuerpo = srv.get(f"/api/runner/{tid}/control?en_pausa={int(en_pausa)}")
            orden["v"] = json.loads(cuerpo).get("orden", "")
        except Exception:
            pass  # corte momentáneo: se mantiene la última orden
        return orden["v"]

    env = {"VIDEO_MODE": "on" if t["video"] else "off", "TRACE_MODE": "retain-on-failure",
           "HEADLESS": os.getenv("HEADLESS", "1"), "BROWSER_CHANNEL": os.getenv("BROWSER_CHANNEL", ""),
           "QA_ID_EJECUCION": tid}
    if t.get("visible"):
        env.update(HEADLESS="0", BROWSER_CHANNEL="", QA_SLOW_MO="110")
    if t["demo"]:
        env["BASE_URL"] = ""
    else:
        env.update(cred)
        env["QA_EXIGIR_REAL"] = "1"  # sin URL no se ejecuta contra el mock: el caso queda BLOQUEADO con aviso
    importlib.reload(nucleo)  # toma cambios del runner sin tener que reiniciarlo
    try:
        resumen = nucleo.ejecutar(proyecto_dir, t["casos"], evid, env, on_resultado, on_log, control=control)
    except RuntimeError as exc:
        on_log(f"ERROR: {exc}")
        vaciar()
        srv.post(f"/api/runner/{tid}/fin", {"error": str(exc), "sin_resultado": t["casos"]})
        return
    vaciar()

    # 2) copia de las evidencias (capturas, textos de BD, traces, reporte html) en la carpeta Evidencias del proyecto
    try:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for f in evid.rglob("*"):
                if f.is_file():
                    z.write(f, f.relative_to(evid).as_posix())
        srv.subir(f"/api/runner/{tid}/evidencias", "evidencias.zip", buf.getvalue())
        print("  Evidencias copiadas a la carpeta Evidencias del proyecto.")
    except Exception as e:
        print(f"  AVISO: no se pudieron copiar las evidencias al proyecto ({e}). Quedan en {evid}")
        resumen["reporte_nativo"] = False

    srv.post(f"/api/runner/{tid}/fin", {**{k: v for k, v in resumen.items() if k != "reporte"},
                                        "evidencias_local": str(evid), "reporte_local": str(resumen.get("reporte", ""))})
    print(f"■ {'Detenido' if resumen.get('detenido') else 'Terminado'}: {resumen.get('PASS', 0)} Passed · {resumen.get('FAIL', 0)} Failed · "
          f"{resumen.get('BLOQUEADO', 0)} no se pudieron ejecutar. Evidencias locales en {evid}")


def main():
    ap = argparse.ArgumentParser(description="Runner local de Gestión automatizada QA")
    ap.add_argument("--servidor", required=True, help="URL de la app web, ej. http://servidor-qa:8080")
    ap.add_argument("--analista", default="", help="Tu nombre (opcional)")
    ap.add_argument("--token", default=os.getenv("QA_RUNNER_TOKEN", ""), help="Token del runner si el servidor lo pide")
    ap.add_argument("--carpeta", default=str(Path.home() / "qa-runner"), help="Carpeta local de trabajo y evidencias")
    ap.add_argument("--una-vez", action="store_true", help="Atender un trabajo y salir")
    a = ap.parse_args()

    srv = Servidor(a.servidor, a.token)
    print("Recuerda: conecta la VPN antes de ejecutar contra el ambiente real.")
    trabajo_dir = Path(a.carpeta)
    trabajo_dir.mkdir(parents=True, exist_ok=True)
    nombre = f"{a.analista or 'runner'}@{platform.node()}"
    identidad = urllib.parse.urlencode({"analista": a.analista, "runner": nombre, "playwright_ts": 1})
    print(f"\nEsperando trabajos en {a.servidor} (Ctrl+C para salir)…")
    while True:
        try:
            estado, cuerpo = srv.get(f"/api/runner/siguiente?{identidad}")
            if estado == 200:
                atender(srv, json.loads(cuerpo), trabajo_dir)
                if a.una_vez:
                    return
            else:
                time.sleep(3)
        except urllib.error.HTTPError as e:
            print(f"Servidor respondió {e.code}: {e.read()[:200]!r}")
            time.sleep(10)
        except urllib.error.URLError as e:
            print(f"No se pudo conectar al servidor ({e.reason}); reintentando…")
            time.sleep(10)
        except KeyboardInterrupt:
            print("\nRunner detenido.")
            return


if __name__ == "__main__":
    main()

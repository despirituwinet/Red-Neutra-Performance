"""Plugin de pytest: navegador, evidencias por paso, trace, resultados por caso (JSONL).

Se carga con `-p qa_core.plugin`. Cada caso escribe una línea en QA_RESULTADOS apenas termina,
para que la app actualice el Excel caso a caso durante la ejecución.
"""
from __future__ import annotations

import base64
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

import pytest

from qa_core import config

CASO_RX = re.compile(r"^CP\d+_\d+$")
# Errores que indican ambiente/datos no disponibles: el caso queda PENDIENTE, no FAIL
BLOQUEO_RX = re.compile(
    r"net::ERR|ERR_CONNECTION|ERR_NAME_NOT_RESOLVED|ECONNREFUSED|ERR_ADDRESS_UNREACHABLE|"
    r"Can't connect to MySQL|OperationalError|no hay credenciales|KeyError: 'DB_|"
    r"No existe el dato|No existe la consulta|no tiene SQL definido|no tiene campos definidos|"
    r"faltan valores para|falta 'identificador'|no tiene '-- mock:'|StepDefinitionNotFoundError", re.I)

# Diccionario global: {nodeid_del_test: Evidencia}.
# Los hooks de pytest-bdd reciben un nodo distinto al del fixture, por eso se comparte aquí.
_EVIDENCIAS: dict = {}


def caso_de(item) -> str:
    for m in item.iter_markers():
        if CASO_RX.match(m.name):
            return m.name.replace("_", "-")
    return item.name


def _slug(t: str) -> str:
    t = re.sub(r"[^\w]+", "_", t, flags=re.UNICODE).strip("_")
    return t[:60]


def _get_ev(request_or_item):
    """Busca el Evidencia del caso actual (por _qa_ev o por el dict global)."""
    ev = getattr(request_or_item, "_qa_ev", None)
    if ev is not None:
        return ev
    nodeid = getattr(request_or_item, "nodeid", None)
    if nodeid and nodeid in _EVIDENCIAS:
        return _EVIDENCIAS[nodeid]
    name = getattr(request_or_item, "name", None)
    if name:
        for key, val in _EVIDENCIAS.items():
            if key.endswith("::" + name) or name in key:
                return val
    return None


@pytest.fixture(scope="session")
def settings():
    return config.load()


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args, settings):
    args = {**browser_type_launch_args, "headless": settings.headless}
    if settings.browser_channel:
        args["channel"] = settings.browser_channel
    return args


class Evidencia:
    def __init__(self, item, settings):
        self.item = item
        self.caso = caso_de(item)
        self.dir = settings.evidencias_dir / self.caso
        self.dir.mkdir(parents=True, exist_ok=True)
        self.n = 0
        self.archivos: list[str] = []
        self.page = None
        item._qa_extras = []
        print(f"[Evidencia] creada caso={self.caso} dir={self.dir}", flush=True)

    def captura(self, nombre: str):
        print(f"[captura] caso={self.caso} paso={nombre!r} page={'SI' if self.page else 'None'} archivos_previos={len(self.archivos)}", flush=True)
        if not self.page:
            print("[captura] → RETURN: self.page es None", flush=True)
            return
        self.n += 1
        ruta = self.dir / f"{self.caso}_{self.n:02d}_{_slug(nombre)}.png"
        from qa_core import ui
        try:
            ui.resaltar(self.page)
        except Exception as e:
            print(f"[captura] → ui.resaltar falló: {e!r}", flush=True)
        try:
            png = self.page.screenshot(full_page=True)
        except Exception as e:
            print(f"[captura] → screenshot falló: {e!r}", flush=True)
            return
        finally:
            try:
                ui.quitar_resaltado(self.page)
            except Exception as e:
                print(f"[captura] → quitar_resaltado falló: {e!r}", flush=True)
        ruta.write_bytes(png)
        self.archivos.append(str(ruta))
        print(f"[captura] → guardado en {ruta}", flush=True)
        try:
            from pytest_html import extras
            self.item._qa_extras.append(extras.png(base64.b64encode(png).decode(), name=f"{self.n:02d} {nombre}"))
        except Exception:
            pass

    def imagen_texto(self, nombre: str, titulo: str, contenido: str, ok: bool | None = None):
        """Captura PNG del resultado de BD (SQL + resultado), con la misma nomenclatura."""
        if not self.page:
            return
        import html as _h
        color = "#0a7d32" if ok else ("#c00000" if ok is False else "#333")
        pag = None
        try:
            pag = self.page.context.browser.new_page()  # contexto aparte: no toca la sesión de WincoreH
            pag.set_viewport_size({"width": 1100, "height": 400})
            pag.set_content(
                "<html><body style='font:14px Segoe UI,Arial;margin:24px;color:#222'>"
                f"<div style='font-size:12px;color:#666'>{_h.escape(self.caso)} · evidencia de base de datos</div>"
                f"<h2 style='margin:6px 0 14px'>{_h.escape(titulo)}</h2>"
                f"<pre style='white-space:pre-wrap;background:#f6f6f6;border:3px solid {color};"
                f"box-shadow:0 0 0 6px rgba(224,0,0,.12);padding:14px;font:13px Consolas,monospace'>"
                f"{_h.escape(contenido)}</pre></body></html>")
            self.n += 1
            ruta = self.dir / f"{self.caso}_{self.n:02d}_{_slug(nombre)}.png"
            pag.screenshot(path=str(ruta), full_page=True)
            self.archivos.append(str(ruta))
        except Exception:
            pass
        finally:
            if pag:
                pag.close()

    def texto(self, nombre: str, contenido: str):
        self.n += 1
        ruta = self.dir / f"{self.caso}_{self.n:02d}_{_slug(nombre)}.txt"
        ruta.write_text(contenido, encoding="utf-8")
        self.archivos.append(str(ruta))
        try:
            from pytest_html import extras
            self.item._qa_extras.append(extras.text(contenido, name=nombre))
        except Exception:
            pass


@pytest.fixture
def evidencia(request, settings):
    print("[fixture] evidencia", flush=True)
    key = request.node.nodeid
    ev = _EVIDENCIAS.get(key)
    if ev is None:
        ev = Evidencia(request.node, settings)
        _EVIDENCIAS[key] = ev
    request.node._qa_ev = ev
    return ev


@pytest.fixture
def dialogos(request):
    return request.node.__dict__.setdefault("_qa_dialogos", [])


@pytest.fixture
def context(browser, settings, request, evidencia, dialogos):
    print("[fixture] context", flush=True)
    grabar = settings.video_mode != "off"
    ctx = browser.new_context(viewport={"width": 1366, "height": 800}, locale="es-PE",
                              record_video_dir=str(evidencia.dir / "video") if grabar else None)
    if settings.trace_mode != "off":
        ctx.tracing.start(screenshots=True, snapshots=True, sources=False, title=evidencia.caso)
    request.node._qa_ctx = ctx
    # Crear la página aquí y asignarla a evidencia para que haya capturas
    # incluso si el caso falla en el primer paso (antes de que se use el fixture page)
    p = ctx.new_page()
    evidencia.page = p
    print(f"[context] página creada para {evidencia.caso} → evidencia.page asignada", flush=True)
    yield ctx
    _cerrar(request.node, settings, fallo=True)


@pytest.fixture
def page(context, evidencia, dialogos):
    print("[fixture] page", flush=True)
    # Reutilizamos la página ya creada en el fixture context
    p = evidencia.page or context.new_page()
    evidencia.page = p

    def _dialogo(d):
        dialogos.append(d.message)
        d.accept()
    p.on("dialog", _dialogo)
    yield p


def _cerrar(item, settings, fallo: bool):
    ctx = getattr(item, "_qa_ctx", None)
    if ctx is None or getattr(item, "_qa_cerrado", False):
        return
    item._qa_cerrado = True
    ev = _get_ev(item)
    if ev is None:
        return
    conservar = lambda modo: modo == "on" or (modo == "retain-on-failure" and fallo)
    if settings.trace_mode != "off":
        destino = ev.dir / f"{ev.caso}_trace.zip"
        try:
            ctx.tracing.stop(path=str(destino) if conservar(settings.trace_mode) else None)
            if conservar(settings.trace_mode):
                ev.archivos.append(str(destino))
        except Exception:
            pass
    paginas = list(ctx.pages)
    try:
        ctx.close()
    except Exception:
        pass
    if settings.video_mode != "off":
        for p in paginas:
            try:
                if p.video and conservar(settings.video_mode):
                    ev.archivos.append(p.video.path())
                elif p.video:
                    Path(p.video.path()).unlink(missing_ok=True)
            except Exception:
                pass


# ---------------------------------------------------------------- pausa entre casos
@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    """Si la web pidió pausa, espera antes de abrir el siguiente caso (nunca a mitad de uno)."""
    ruta = os.getenv("QA_PAUSA", "")
    if not ruta or not Path(ruta).exists():
        return
    aviso = Path(ruta + ".ok")   # le dice al runner que la pausa ya es efectiva
    aviso.touch()
    try:
        while Path(ruta).exists():
            time.sleep(0.5)
    finally:
        aviso.unlink(missing_ok=True)


# ---------------------------------------------------------------- pasos (pytest-bdd)
def pytest_bdd_before_scenario(request, feature, scenario):
    request.node._qa_pasos = []
    request.node._qa_inicio = datetime.now()


def pytest_bdd_before_step(request, feature, scenario, step, step_func):
    from qa_core import ui
    ui.FOCO.clear()


def pytest_bdd_after_step(request, feature, scenario, step, step_func, step_func_args):
    request.node._qa_pasos.append({"texto": f"{step.keyword} {step.name}", "ok": True})
    ev = _get_ev(request.node) or _get_ev(request)
    print(f"[after_step] paso={step.name!r} ev={'SI' if ev else 'None'} page={'SI' if (ev and ev.page) else 'None'}", flush=True)
    if ev:
        ev.captura(step.name)


def pytest_bdd_step_error(request, feature, scenario, step, step_func, step_func_args, exception):
    request.node._qa_pasos.append({"texto": f"{step.keyword} {step.name}", "ok": False,
                                   "error": str(exception).splitlines()[0][:400] if str(exception) else type(exception).__name__})
    ev = _get_ev(request.node) or _get_ev(request)
    if ev:
        ev.captura(f"ERROR {step.name}")


def pytest_bdd_step_func_lookup_error(request, feature, scenario, step, exception):
    request.node.__dict__.setdefault("_qa_pasos", []).append(
        {"texto": f"{step.keyword} {step.name}", "ok": False, "error": "Paso sin programar"})


# ---------------------------------------------------------------- resultado por caso
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" or (rep.when == "setup" and rep.failed):
        s = config.load()
        # Si el caso falló y no hay evidencias, intentar una captura final
        # usando la página del contexto antes de cerrarlo
        ev = _get_ev(item)
        ctx = getattr(item, "_qa_ctx", None)
        if rep.failed and ev is not None and ctx is not None and not ev.archivos:
            try:
                p = ctx.pages[0] if ctx.pages else ctx.new_page()
                ev.page = p
                ev.captura("FALLO FINAL")
            except Exception:
                pass
        _cerrar(item, s, fallo=rep.failed)
        extras = getattr(item, "_qa_extras", [])
        if extras:
            rep.extras = getattr(rep, "extras", []) + extras
        _escribir_resultado(item, rep, s)


def pytest_runtest_teardown(item, nextitem):
    _EVIDENCIAS.pop(getattr(item, "nodeid", ""), None)


def _escribir_resultado(item, rep, s):
    if not s.resultados_jsonl:
        return
    error = ""
    if rep.failed:
        error = str(getattr(rep, "longreprtext", "") or rep.longrepr)
    if rep.passed:
        estado = "PASS"
    elif BLOQUEO_RX.search(error):
        estado = "BLOQUEADO"
    else:
        estado = "FAIL"
    pasos = getattr(item, "_qa_pasos", [])
    causa = next((p.get("error") for p in pasos if not p["ok"]), "") or _resumen(error)
    ev = _get_ev(item)
    linea = {
        "caso": caso_de(item), "estado": estado,
        "inicio": getattr(item, "_qa_inicio", datetime.now()).isoformat(timespec="seconds"),
        "fin": datetime.now().isoformat(timespec="seconds"),
        "duracion_s": round(rep.duration, 1), "pasos": pasos, "causa": causa,
        "evidencias": [str(Path(a).resolve()) for a in (ev.archivos if ev else [])],
        "modo": "DEMO (mock)" if s.es_mock else "Ambiente real",
    }
    s.resultados_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with open(s.resultados_jsonl, "a", encoding="utf-8") as f:
        f.write(json.dumps(linea, ensure_ascii=False) + "\n")

    # Ficha Word por caso: solo en ambiente real. Si un caso deja de estar en
    # PASS, se retira la ficha anterior para no dejar documentación engañosa.
    if not s.es_mock:
        caso = linea["caso"]
        try:
            from qa_core.documentacion import eliminar_caso, generar_caso

            if caso and estado == "PASS":
                generar_caso(
                    s.proyecto_dir,
                    caso,
                    estado="PASS",
                    pasos_ejecutados=pasos,
                )
            elif caso:
                eliminar_caso(s.proyecto_dir, caso)
        except Exception as exc:  # no tumbar el caso por un problema de formato
            print(
                f"[documentacion] No se pudo actualizar la ficha de {caso}: {exc}",
                flush=True,
            )


def _resumen(error: str) -> str:
    for l in error.splitlines():
        l = l.strip()
        if l.startswith("E ") and len(l) > 3:
            return l[2:].strip()[:400]
    return error.strip().splitlines()[-1][:400] if error.strip() else ""


def pytest_configure(config):
    config.addinivalue_line("markers", "CP: identificador de caso de prueba")
    print("[plugin] qa_core.plugin cargado", flush=True)
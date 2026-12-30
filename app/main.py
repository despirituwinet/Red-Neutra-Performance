"""Gestión automatizada QA · servidor web (FastAPI).

Arranque:  uvicorn app.main:app --host 0.0.0.0 --port 8080
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import zipfile
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
load_dotenv()

from fastapi import Body, Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, SecretStr
from starlette.concurrency import run_in_threadpool

from app import acceso, anexos, automatizacion, datos_editor, ejecucion, github_routes, ia, ia_config, permisos, pipeline, seccion4, storage, testsuite, versiones
from app.comun import MAX_MB, buscar, guardar_subida, requiere
from app.estado import Proyecto, analistas, hoy, lock

app = FastAPI(title="Gestión automatizada QA")
STATIC = Path(__file__).parent / "static"
EXT_DFT = (".docx", ".pdf", ".md", ".txt")
RUNNER_TOKEN = os.getenv("QA_RUNNER_TOKEN", "")
ejecucion.cargar()
app.middleware("http")(acceso.filtro)
app.include_router(acceso.rutas)
app.include_router(seccion4.rutas)
app.include_router(github_routes.router)

# Servir /static (app.css, app.js, etc.)
if STATIC.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


def _plantilla(nombre: str) -> str:
    return (STATIC / nombre).read_text(encoding="utf-8")


@app.get("/", response_class=HTMLResponse)
def inicio(u: dict = Depends(acceso.usuario_actual)):
    storage.sincronizar()
    sesion = json.dumps(u, ensure_ascii=False).replace("<", "\\u003c")
    github = permisos.acceso_total(u["rol"])
    enlace_github = '<a href="/github" data-seccion="github">GitHub</a>' if github else ""
    return (_plantilla("index.html").replace("<!-- SECCION 4 -->", _plantilla("seccion4.html"))
            .replace("<!-- OPCION GITHUB -->", enlace_github)
            .replace("{/*SESION*/}", sesion))


@app.get("/github", response_class=HTMLResponse)
def pagina_github():
    return _plantilla("github.html")


@app.get("/login", response_class=HTMLResponse)
def login():
    return _plantilla("login.html")


@app.get("/api/config")
def config(request: Request):
    ok, motivo = ia.disponible()
    cfg_ia = ia_config.cargar()
    modelo = cfg_ia.get("modelo") or getattr(ia, "MODELO_ENV", "—")
    return {"analistas": analistas(), "ia": {"disponible": ok, "motivo": motivo, "modelo": modelo},
            "servidor_ejecuta": ejecucion.SERVIDOR_EJECUTA or _ejecucion_en_este_equipo(request),
            "ejecucion_en_este_equipo": _ejecucion_en_este_equipo(request), "runner_token": bool(RUNNER_TOKEN),
            "credenciales_solo_runner": ejecucion.CREDENCIALES_SOLO_RUNNER, "hoy": hoy()}


# ------------------------------------------------------------------ proyectos
@app.get("/api/proyectos")
def proyectos(u: dict = Depends(acceso.usuario_actual)):
    return [p.resumen() for p in Proyecto.todos() if permisos.ve_proyecto(u, p.slug)]


@app.post("/api/proyectos")
async def nuevo(nombre: str = Form(...), analista: str = Form(...), archivo: UploadFile = File(...),
                motor: str = Form("api"), adicionales: list[UploadFile] = File(default=[])):
    ext = Path(archivo.filename or "").suffix.lower()
    if ext not in EXT_DFT:
        raise HTTPException(400, "Sube el DFT en .docx, .pdf o .md")
    subidos = await _leer_anexos(adicionales)   # antes de crear el proyecto, por si alguno no se acepta
    p = Proyecto.crear(nombre.strip() or Path(archivo.filename).stem, analista)
    destino = await guardar_subida(archivo, p.dir / "Documento" / Path(archivo.filename).name)
    p.data.update(dft=destino.name, etapa="procesando", motor=motor)
    p.guardar()
    for nombre_anexo, datos in subidos:
        anexos.guardar(p, nombre_anexo, datos, analista)
    pipeline.iniciar(p, destino)
    return p.resumen()


@app.post("/api/proyectos/importar")
async def importar_testsuite(nombre: str = Form(...), analista: str = Form(...), archivo: UploadFile = File(...)):
    """Proyecto que ya tiene testsuite (creada fuera de la app): entra directo a revisión/aprobación."""
    if not (archivo.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(400, "Sube la testsuite en .xlsx")
    p = Proyecto.crear(nombre.strip(), analista)
    destino = await guardar_subida(archivo, p.dir / "TestSuit" / Path(archivo.filename).name)
    errores = testsuite.validar(destino)
    if errores:
        raise HTTPException(422, "La testsuite no tiene el formato esperado: " + "; ".join(errores))
    testsuite.completar(destino)
    p.data.update(testsuite=destino.name, etapa="generado", ia_modo="importado")
    p.guardar()
    storage.sincronizar_archivo(destino)
    return p.resumen()


@app.get("/api/proyectos/{slug}")
def proyecto(slug: str):
    return buscar(slug).resumen()


@app.delete("/api/proyectos/{slug}")
def eliminar_proyecto(slug: str, u: dict = Depends(acceso.usuario_actual)):
    """Borra el proyecto completo: documentos, testsuite, evidencias y ejecuciones. No se puede deshacer."""
    p = buscar(slug)
    if p.data.get("etapa") == "procesando" and pipeline.progreso(slug)["estado"] != "sin_proceso":
        raise HTTPException(409, "El DFT se está procesando. Espera a que termine para eliminar el proyecto.")
    if ejecucion.en_curso(slug):
        raise HTTPException(409, "Hay una ejecución en curso. Detenla antes de eliminar el proyecto.")
    with lock(slug):
        # Primero se aparta la carpeta: si Windows tiene un archivo abierto falla aquí y no se borra nada a medias.
        papelera = p.dir.parent / "_eliminando" / f"{slug}-{secrets.token_hex(4)}"
        papelera.parent.mkdir(exist_ok=True)
        try:
            p.dir.rename(papelera)
        except OSError:
            raise HTTPException(423, "No se pudo eliminar: cierra los archivos del proyecto que tengas abiertos.")
        try:
            storage.borrar(p.dir)
        except Exception as e:
            papelera.rename(p.dir)
            raise HTTPException(503, "No se pudo borrar el proyecto de Supabase. Intenta de nuevo.") from e
        shutil.rmtree(papelera, ignore_errors=True)
        ejecucion.olvidar(slug)
    print(f"[proyectos] {u['usuario']} eliminó {slug}", flush=True)
    return {"ok": True}


# ------------------------------------------------------------------ documentos y versiones
async def _leer_anexos(archivos: list[UploadFile]) -> list[tuple[str, bytes]]:
    out = []
    for f in archivos:
        if not f.filename:
            continue
        datos = await f.read()
        if len(datos) > MAX_MB * 1024 * 1024:
            raise HTTPException(413, f"{f.filename} supera {MAX_MB} MB")
        if not datos:
            raise HTTPException(400, f"{f.filename} está vacío")
        out.append((f.filename, datos))
    return out


def _documentos(p: Proyecto) -> dict:
    """Documentación de la versión actual y qué se puede hacer con ella."""
    etapa, comparando = p.data.get("etapa"), versiones.comparando(p)
    modo = {"generado": "version", "aprobado": "version", "automatizado": "version",
            "esperando_manual": "corregir", "error": "corregir"}.get(etapa, "")
    colgado = etapa == "procesando" and pipeline.progreso(p.slug)["estado"] == "sin_proceso"   # se cerró la app
    return {"version": versiones.numero(p), "comparando": comparando, "modo": "corregir" if colgado else modo,
            "puede_cancelar": comparando and (colgado or modo == "corregir"), "etapa": etapa,
            "dft": p.data.get("dft", ""), "motor": p.data.get("motor") or "api",
            "fecha": p.data.get("version_fecha") or versiones._fecha(p.data.get("creado", "")),
            "analista": p.data.get("version_por") or p.data.get("creado_por", ""), "testsuite": p.data.get("testsuite", ""),
            "anexos": [{k: v for k, v in a.items() if k != "huella"} for a in anexos.lista(p)],
            "versiones": p.data.get("versiones") or []}


@app.get("/api/proyectos/{slug}/documentos")
def documentos(slug: str):
    return _documentos(buscar(slug))


@app.post("/api/proyectos/{slug}/version")
async def nueva_version(slug: str, analista: str = Form(...), motor: str = Form("api"),
                        archivo: UploadFile | None = File(default=None),
                        adicionales: list[UploadFile] = File(default=[]), quitar: list[str] = Form(default=[])):
    """Sube documentos nuevos o corregidos a un proyecto existente y repite el análisis."""
    dft_nuevo = None
    if archivo and archivo.filename:
        if Path(archivo.filename).suffix.lower() not in EXT_DFT:
            raise HTTPException(400, "Sube el DFT en .docx, .pdf o .md")
        dft_nuevo = (anexos.nombre_seguro(archivo.filename), (await _leer_anexos([archivo]))[0][1])
    subidos = await _leer_anexos(adicionales)

    def aplicar():
        with lock(slug):
            p = buscar(slug)
            estado = _documentos(p)
            if not estado["modo"]:
                raise HTTPException(409, "Espera a que termine el análisis en curso")
            if any(t["slug"] == slug and t["estado"] in ("tomado", "corriendo") for t in ejecucion.TRABAJOS.values()):
                raise HTTPException(409, "Hay una ejecución en curso: espera a que termine o detenla")
            actual = p.dir / "Documento" / (p.data.get("dft") or "-")
            storage.bajar(actual)
            if not dft_nuevo and not actual.exists():
                raise HTTPException(400, "Este proyecto no tiene DFT: sube uno para comparar")
            if estado["modo"] == "version":
                mismo_dft = not dft_nuevo or (actual.exists() and actual.read_bytes() == dft_nuevo[1])
                huellas = {(a["original"], a["huella"]) for a in anexos.lista(p) if a["id"] not in quitar}
                if mismo_dft and not quitar and all((anexos.nombre_seguro(n), anexos.huella(d)) in huellas for n, d in subidos):
                    raise HTTPException(400, "No hay cambios: sube un DFT distinto o cambia los archivos complementarios")
            try:
                pipeline.cambiar_documentos(p, dft_nuevo, subidos, quitar, analista, motor)
            except PermissionError as e:
                raise HTTPException(423, f"Cierra el archivo {Path(e.filename or '').name}: está abierto en otro programa")
            return p.resumen()
    return await run_in_threadpool(aplicar)


@app.post("/api/proyectos/{slug}/version/cancelar")
def cancelar_version(slug: str):
    p = buscar(slug)
    if not _documentos(p)["puede_cancelar"]:
        raise HTTPException(409, "No hay una versión en preparación por cancelar")
    try:
        pipeline.cancelar_version(p)
    except PermissionError as e:
        raise HTTPException(423, f"Cierra el archivo {Path(e.filename or '').name}: está abierto en otro programa")
    return p.resumen()


def _completar_testsuite(p: Proyecto):
    """Los proyectos creados antes de la columna Horas Estimadas (o con ella en minutos) la reciben al descargar su testsuite."""
    f = p.testsuite
    if not f:
        return
    storage.bajar(f)
    if not f.is_file():
        return
    try:
        with lock(p.slug):
            if testsuite.completar(f):
                storage.sincronizar_archivo(f)
    except testsuite.ExcelAbierto as e:
        raise HTTPException(423, str(e))


@app.get("/api/proyectos/{slug}/version/{n}/{tipo}")
def descargar_version(slug: str, n: int, tipo: Literal["dft", "testsuite"]):
    p = buscar(slug)
    carpeta = "Documento" if tipo == "dft" else "TestSuit"
    if n == versiones.numero(p) and not versiones.comparando(p):
        nombre, f = p.data.get(tipo), p.dir / carpeta
        if tipo == "testsuite":
            _completar_testsuite(p)
    else:
        nombre = next((v.get(tipo) for v in p.data.get("versiones") or [] if v["n"] == n), "")
        f = p.dir / carpeta / f"v{n}"
    if not nombre:
        raise HTTPException(404, "Esa versión no tiene ese archivo")
    storage.bajar(f / nombre)
    if not (f / nombre).is_file():
        raise HTTPException(404, "No se encontró el archivo de esa versión")
    return FileResponse(f / nombre, filename=f"v{n} - {nombre}")


class Decision(BaseModel):
    caso: str
    accion: Literal["retirar", "mantener"]
    analista: str


@app.post("/api/proyectos/{slug}/version/decidir")
def decidir_retiro(slug: str, d: Decision):
    p = buscar(slug)
    requiere(p, "generado")
    try:
        versiones.decidir(p, d.caso, d.accion, d.analista)
    except ValueError as e:
        raise HTTPException(409, str(e))
    except testsuite.ExcelAbierto as e:
        raise HTTPException(423, str(e))
    return p.resumen()


@app.get("/api/proyectos/{slug}/progreso")
def progreso(slug: str):
    buscar(slug)
    return pipeline.progreso(slug)


@app.post("/api/proyectos/{slug}/manual")
async def manual(slug: str, archivo: UploadFile = File(...)):
    p = buscar(slug)
    requiere(p, "esperando_manual", "error")
    try:
        data = json.loads((await archivo.read()).decode("utf-8-sig"))
        pipeline.importar_manual(p, data)
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(422, f"JSON no válido: {e}")
    except testsuite.ExcelAbierto as e:
        raise HTTPException(423, str(e))
    return p.resumen()


DESCARGAS = {"testsuite": lambda p: p.testsuite,
             "md": lambda p: p.dir / "Documento" / p.data.get("md", "-"),
             "paquete": lambda p: p.dir / "Observaciones" / "paquete_analisis_IA.md",
             "observaciones": lambda p: max((p.dir / "Observaciones").glob("observaciones_DFT_*.md"), default=None),
             "defectos": lambda p: max((p.dir / "Observaciones").glob("defectos_*.md"), default=None)}


@app.get("/api/proyectos/{slug}/descargar/{tipo}")
def descargar(slug: str, tipo: str):
    p = buscar(slug)
    if tipo not in DESCARGAS:
        raise HTTPException(404)
    if tipo == "testsuite":
        _completar_testsuite(p)
    f = DESCARGAS[tipo](p)
    if f:
        storage.bajar(Path(f))
    if not f or not Path(f).exists():
        raise HTTPException(404, "Aún no existe ese archivo")
    return FileResponse(f, filename=Path(f).name)


@app.get("/api/proyectos/{slug}/archivo")
def archivo(slug: str, ruta: str):
    """Evidencias y reportes dentro de la carpeta del proyecto."""
    p = buscar(slug)
    f = (p.dir / ruta).resolve()
    if not f.is_relative_to(p.dir.resolve()):
        raise HTTPException(404)
    storage.bajar(f)
    if not f.is_file():
        raise HTTPException(404)
    cabeceras = None
    if f.suffix.lower() == ".html":
        cabeceras = {"Content-Security-Policy": "sandbox allow-scripts; connect-src 'none'; form-action 'none'"}
    return FileResponse(f, filename=f.name if f.suffix.lower() != ".html" else None, headers=cabeceras)


@app.get("/api/proyectos/{slug}/reporte-playwright/{tid}/{recurso:path}")
def reporte_playwright(slug: str, tid: str, recurso: str):
    from app import reportes_playwright

    p = buscar(slug)
    t = ejecucion.TRABAJOS.get(tid)
    if not t or t["slug"] != slug or not t.get("resumen", {}).get("reporte_nativo") or not t.get("casos"):
        raise HTTPException(404, "No hay reporte de Playwright para esta ejecución.")
    return reportes_playwright.servir(p, t, recurso)


@app.get("/api/proyectos/{slug}/video")
def video(slug: str, ruta: str):
    """Sirve un video desde la carpeta de evidencias del proyecto."""
    p = buscar(slug)
    f = (p.dir / ruta).resolve()
    storage.bajar(f)
    if p.dir.resolve() not in f.parents or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, media_type="video/webm")


@app.get("/api/proyectos/{slug}/trace")
def trace(slug: str, ruta: str):
    """Sirve un trace (zip) desde la carpeta de evidencias del proyecto."""
    p = buscar(slug)
    f = (p.dir / ruta).resolve()
    storage.bajar(f)
    if p.dir.resolve() not in f.parents or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, media_type="application/zip")


# ------------------------------------------------------------------ revisión y aprobación
@app.get("/api/proyectos/{slug}/casos")
def casos(slug: str):
    p = buscar(slug)
    if not p.testsuite or not p.testsuite.exists():
        return []
    pend = datos_editor.casos_con_pendientes(p) if p.data.get("etapa") == "automatizado" else {}
    return [c | {"pendientes": pend.get(c["caso"], [])} for c in testsuite.leer_casos(p.testsuite)]


# ------------------------------------------------------------------ automatización y ejecución
class Automatizar(BaseModel):
    motor: Literal["playwright-ts"] | None = None


@app.post("/api/proyectos/{slug}/automatizar")
def automatizar(slug: str, a: Automatizar | None = None):
    p = buscar(slug)
    requiere(p, "aprobado", "automatizado")
    with lock(slug):
        p.recargar()
        if ejecucion.automatizacion_en_uso(slug):
            raise HTTPException(409, "Detén o termina la ejecución del proyecto antes de regenerar la automatización.")
        try:
            return automatizacion.aplicar(p)
        except testsuite.ExcelAbierto as e:
            raise HTTPException(423, str(e))


@app.get("/api/proyectos/{slug}/automatizacion")
def estado_automatizacion(slug: str):
    p = buscar(slug)
    return (p.data.get("automatizacion") or {}) | {"preparada": automatizacion.preparada(p)}


@app.get("/api/proyectos/{slug}/datos-prueba")
def datos_prueba(slug: str):
    p = buscar(slug)
    requiere(p, "automatizado")
    return datos_editor.resumen(p)


class Dato(BaseModel):
    identificador: str = ""
    consulta: str = ""
    campos: dict[str, str] = {}
    analista: str


@app.put("/api/proyectos/{slug}/datos-prueba/dato/{nombre}")
def guardar_dato(slug: str, nombre: str, d: Dato):
    p = buscar(slug)
    requiere(p, "automatizado")
    try:
        with lock(slug):
            datos_editor.guardar_dato(p, nombre, d.identificador, d.consulta, d.campos, d.analista)
            storage.subir(p.dir / "casos" / "datos")
    except ValueError as e:
        raise HTTPException(422, str(e))
    return datos_editor.leer_dato(p, nombre)


class ConsultaIn(BaseModel):
    esquema: str
    esperado: str = ">=1"
    mock: str = ""
    sql: str
    analista: str


@app.put("/api/proyectos/{slug}/datos-prueba/consulta/{nombre}")
def guardar_consulta(slug: str, nombre: str, q: ConsultaIn):
    p = buscar(slug)
    requiere(p, "automatizado")
    try:
        with lock(slug):
            datos_editor.guardar_consulta(p, nombre, q.esquema, q.esperado, q.mock, q.sql, q.analista)
            storage.subir(p.dir / "casos" / "sql")
    except ValueError as e:
        raise HTTPException(422, str(e))
    return datos_editor.leer_consulta(p, nombre)


class Asignar(BaseModel):
    casos: list[str]
    analista: str = ""
    asignado: str = ""


@app.post("/api/proyectos/{slug}/asignar")
def asignar(slug: str, a: Asignar):
    p = buscar(slug)
    destino = a.asignado or a.analista
    with lock(slug):
        testsuite.modificar(p.testsuite, {c: {"Asignado": destino or None} for c in a.casos})
        storage.sincronizar_archivo(p.testsuite)
    return {"ok": True}


def _ejecucion_en_este_equipo(request: Request) -> bool:
    locales = {"127.0.0.1", "::1", "localhost"}
    return (os.name == "nt" and not ejecucion.CREDENCIALES_SOLO_RUNNER
            and request.client is not None and request.client.host in locales
            and request.url.hostname in locales)


class Ejecutar(BaseModel):
    casos: list[str]
    analista: str
    visible: bool = False
    video: bool = False
    demo: bool = False
    credenciales: dict | None = None


@app.post("/api/proyectos/{slug}/ejecutar")
def ejecutar(slug: str, e: Ejecutar, request: Request):
    p = buscar(slug)
    requiere(p, "aprobado", "automatizado")
    if not e.casos:
        raise HTTPException(400, "Selecciona al menos un caso")
    if ejecucion.CREDENCIALES_SOLO_RUNNER and e.credenciales:
        raise HTTPException(400, "Configura las credenciales de WincoreH y BD en el runner local.")
    cred = {k: v for k, v in (e.credenciales or {}).items()
            if k in ("BASE_URL", "APP_USER", "APP_PASSWORD", "DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD")} or None
    if not e.demo and not ejecucion.CREDENCIALES_SOLO_RUNNER and not (cred or {}).get("BASE_URL"):
        raise HTTPException(400, "Guarda primero las credenciales de la aplicación (paso 5)")
    with lock(slug):
        p.recargar()
        if not automatizacion.preparada(p):
            if ejecucion.automatizacion_en_uso(slug):
                raise HTTPException(409, "Termina la ejecución anterior para actualizar la automatización.")
            try:
                automatizacion.aplicar(p)
            except testsuite.ExcelAbierto as exc:
                raise HTTPException(423, str(exc)) from exc
        auto = {c["caso"]: c["automatizado"] for c in testsuite.leer_casos(p.testsuite)}
        no_auto = [c for c in e.casos if auto.get(c) != "Si"]
        if no_auto:
            raise HTTPException(409, f"Estos casos aún no tienen todos sus pasos programados: {', '.join(no_auto[:10])}")
        automatizacion.actualizar_plantillas(p)
        t = ejecucion.crear(p, e.casos, e.analista, e.video, e.demo, cred,
                            visible=e.visible, equipo_local=_ejecucion_en_este_equipo(request))
    return {k: v for k, v in t.items() if k not in ("log", "credenciales")}


@app.get("/api/ejecuciones/{tid}")
def trabajo(tid: str, desde: int = 0):
    t = ejecucion.TRABAJOS.get(tid)
    if not t:
        raise HTTPException(404)
    return {k: v for k, v in t.items() if k not in ("log", "credenciales")} | {
        "log": t["log"][desde:], "log_total": len(t["log"])}


class Control(BaseModel):
    accion: Literal["pausar", "continuar", "detener"]


@app.post("/api/ejecuciones/{tid}/control")
def controlar(tid: str, c: Control):
    if tid not in ejecucion.TRABAJOS:
        raise HTTPException(404)
    try:
        t = ejecucion.ordenar(tid, c.accion)
    except ejecucion.ControlError as e:
        raise HTTPException(409, str(e))
    return {"estado": t["estado"], "orden": t.get("orden", "")}


@app.get("/api/ejecuciones")
def trabajos(slug: str = ""):
    return [{k: v for k, v in t.items() if k not in ("log", "resultados", "credenciales")}
            for t in ejecucion.TRABAJOS.values() if not slug or t["slug"] == slug][-30:]


# ------------------------------------------------------------------ Análisis de HTML
def _capturar_html(cred: dict) -> str:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(cred.get("BASE_URL", ""))
        if page.locator("input[type=password]").count() > 0:
            page.locator("input:not([type=password]):not([type=hidden])").first.fill(cred.get("APP_USER", ""))
            page.locator("input[type=password]").first.fill(cred.get("APP_PASSWORD", ""))
            page.get_by_role("button", name=re.compile("Ingresar|Iniciar sesión|Entrar|Login|Aceptar", re.I)).first.click()
            page.wait_for_load_state()
        page.wait_for_selector("#mainmenu li.menu-dropdown", timeout=10_000)
        htmls = [page.content()]
        base_url = page.url
        enlaces = page.locator("#mainmenu a")
        total = enlaces.count()
        hrefs = []
        for i in range(total):
            try:
                href = enlaces.nth(i).get_attribute("href")
                if href and href not in hrefs and href != "#" and not href.startswith("javascript"):
                    hrefs.append(href)
            except Exception:
                pass
        for href in hrefs:
            try:
                url = href if href.startswith("http") else base_url.rstrip("/") + "/" + href.lstrip("/")
                page.goto(url)
                page.wait_for_load_state(timeout=5_000)
                page.wait_for_timeout(1_000)
                htmls.append(page.content())
            except Exception:
                pass
        browser.close()
    return "\n".join(dict.fromkeys(htmls))


@app.post("/api/proyectos/{slug}/analizar-html")
async def analizar_html(slug: str, credenciales: dict = Body(default=None)):
    """Captura el HTML de la página actual y lo envía a DeepSeek para generar el mapa de elementos."""
    p = buscar(slug)
    if ejecucion.CREDENCIALES_SOLO_RUNNER:
        raise HTTPException(403, "La captura de WincoreH está deshabilitada en el servidor compartido.")
    cred = (credenciales or p.data.get("credenciales") or {})
    if not cred.get("BASE_URL"):
        raise HTTPException(400, "No hay credenciales guardadas (URL de la aplicación). Guarda las credenciales primero.")
    try:
        html = await run_in_threadpool(_capturar_html, cred)
    except Exception as e:
        raise HTTPException(500, f"Error al capturar HTML: {e}")

    logs = []
    try:
        resultado = await run_in_threadpool(ia.analizar_html, html, logs.append)
    except ia.IAError as e:
        raise HTTPException(500, str(e))

    mapa_path = p.dir / "mapa_pagina.json"
    mapa_path.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    storage.sincronizar_archivo(mapa_path)
    return {"ok": True, "elementos": len(resultado.get("elementos", [])), "logs": logs}


# ------------------------------------------------------------------ IA (config desde el front)
@app.get("/api/ia/estado")
def api_ia_estado():
    return ia_config.estado()


class IAConfig(BaseModel):
    proveedor: str = "deepseek"
    modelo: str = ""
    api_key: SecretStr = SecretStr("")

    def seleccion(self) -> tuple[str, str, str]:
        cfg = ia_config.cargar(self.proveedor)
        return self.proveedor, self.modelo.strip() or cfg["modelo"], self.api_key.get_secret_value().strip()


@app.post("/api/ia/config")
def api_ia_config(body: IAConfig):
    try:
        proveedor, modelo, api_key = body.seleccion()
        mensaje = ia.probar_conexion(proveedor, modelo, api_key) if api_key else "Selección guardada."
        ia_config.guardar(proveedor, modelo, api_key)
    except (ia_config.ConfigIAError, ia.IAError) as e:
        raise HTTPException(422, str(e)) from e
    return {"ok": True, "mensaje": mensaje, "estado": ia_config.estado()}


@app.post("/api/ia/probar")
def api_ia_probar(body: IAConfig):
    try:
        mensaje = ia.probar_conexion(*body.seleccion())
    except (ia_config.ConfigIAError, ia.IAError) as e:
        return {"ok": False, "mensaje": str(e)}
    return {"ok": True, "mensaje": mensaje}


@app.delete("/api/ia/config")
def api_ia_borrar(proveedor: str | None = None):
    try:
        ia_config.borrar(proveedor)
    except ia_config.ConfigIAError as e:
        raise HTTPException(422, str(e)) from e
    return {"ok": True, "estado": ia_config.estado()}


# ------------------------------------------------------------------ API del runner local
def _token(request: Request, x_runner_token: str | None = Header(None)):
    """El runner no inicia sesión: usa QA_RUNNER_TOKEN o, si no está configurado, corre en este mismo equipo."""
    if RUNNER_TOKEN:
        if not secrets.compare_digest((x_runner_token or "").encode(), RUNNER_TOKEN.encode()):
            raise HTTPException(401, "Token de runner inválido")
    elif not request.client or request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(401, "Configura QA_RUNNER_TOKEN en el servidor y en el runner para usarlo desde otro equipo")


@app.get("/api/runner/siguiente", dependencies=[Depends(_token)])
def runner_siguiente(analista: str = "", runner: str = "", playwright_ts: bool = False):
    t = ejecucion.siguiente_para(analista, runner, playwright_ts=playwright_ts)
    if not t:
        return Response(status_code=204)
    return {k: t[k] for k in ("id", "slug", "proyecto", "casos", "video", "demo", "fecha_dir")} | {
        "credenciales": t.get("credenciales"), "motor_automatizacion": t["motor_automatizacion"],
        "visible": t.get("visible", False)
    }


@app.get("/api/runner/paquete/{slug}", dependencies=[Depends(_token)])
def runner_paquete(slug: str):
    return Response(ejecucion.paquete(buscar(slug)), media_type="application/zip")


@app.get("/api/runner/{tid}/control", dependencies=[Depends(_token)])
def runner_control(tid: str, en_pausa: bool = False):
    if tid not in ejecucion.TRABAJOS:
        raise HTTPException(404)
    return {"orden": ejecucion.orden_para_runner(tid, en_pausa)}


@app.post("/api/runner/{tid}/log", dependencies=[Depends(_token)])
async def runner_log(tid: str, request: Request):
    for l in (await request.json()).get("lineas", []):
        ejecucion.log(tid, l)
    return {"ok": True}


@app.post("/api/runner/{tid}/resultado", dependencies=[Depends(_token)])
async def runner_resultado(tid: str, request: Request):
    if tid not in ejecucion.TRABAJOS:
        raise HTTPException(404)
    ejecucion.aplicar_resultado(tid, await request.json())
    return {"ok": True}


@app.post("/api/runner/{tid}/evidencias", dependencies=[Depends(_token)])
def runner_evidencias(tid: str, archivo: UploadFile = File(...)):
    if tid not in ejecucion.TRABAJOS:
        raise HTTPException(404)
    try:
        ejecucion.guardar_evidencias(tid, archivo.file)
    except (zipfile.BadZipFile, zipfile.LargeZipFile):
        raise HTTPException(422, "El archivo de evidencias no es un ZIP válido.") from None
    return {"ok": True}


@app.post("/api/runner/{tid}/fin", dependencies=[Depends(_token)])
async def runner_fin(tid: str, request: Request):
    ejecucion.finalizar(tid, await request.json())
    return {"ok": True}
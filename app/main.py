"""Gestión automatizada QA · servidor web (FastAPI).

Arranque:  uvicorn app.main:app --host 0.0.0.0 --port 8080
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
load_dotenv()

from fastapi import Body, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, SecretStr
from starlette.concurrency import run_in_threadpool

from app import anexos, automatizacion, datos_editor, ejecucion, ia, ia_config, pipeline, storage, testsuite, versiones
from app.estado import Proyecto, analistas, hoy, lock

app = FastAPI(title="Gestión automatizada QA")
STATIC = Path(__file__).parent / "static"
MAX_MB = 50
EXT_DFT = (".docx", ".pdf", ".md", ".txt")
RUNNER_TOKEN = os.getenv("QA_RUNNER_TOKEN", "")
ejecucion.cargar()

# Servir /static (app.css, app.js, etc.)
if STATIC.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


def _p(slug: str) -> Proyecto:
    if not re.fullmatch(r"[a-z0-9-]+", slug):
        raise HTTPException(404, "Proyecto no encontrado")
    p = Proyecto(slug)
    if not p.data:
        raise HTTPException(404, "Proyecto no encontrado")
    return p


def _requiere(p: Proyecto, *etapas):
    if p.data.get("etapa") not in etapas:
        raise HTTPException(409, f"Acción no disponible en la etapa '{p.data.get('etapa')}'")


async def _guardar_subida(f: UploadFile, destino: Path):
    datos = await f.read()
    if len(datos) > MAX_MB * 1024 * 1024:
        raise HTTPException(413, f"El archivo supera {MAX_MB} MB")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(datos)
    storage.sincronizar_archivo(destino)
    return destino


@app.get("/", response_class=HTMLResponse)
def inicio():
    storage.sincronizar()
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/api/config")
def config():
    ok, motivo = ia.disponible()
    cfg_ia = ia_config.cargar()
    modelo = cfg_ia.get("modelo") or getattr(ia, "MODELO_ENV", "—")
    return {"analistas": analistas(), "ia": {"disponible": ok, "motivo": motivo, "modelo": modelo},
            "servidor_ejecuta": ejecucion.SERVIDOR_EJECUTA, "runner_token": bool(RUNNER_TOKEN),
            "credenciales_solo_runner": ejecucion.CREDENCIALES_SOLO_RUNNER, "hoy": hoy()}


# ------------------------------------------------------------------ proyectos
@app.get("/api/proyectos")
def proyectos():
    return [p.resumen() for p in Proyecto.todos()]


@app.post("/api/proyectos")
async def nuevo(nombre: str = Form(...), analista: str = Form(...), archivo: UploadFile = File(...),
                motor: str = Form("api"), adicionales: list[UploadFile] = File(default=[])):
    ext = Path(archivo.filename or "").suffix.lower()
    if ext not in EXT_DFT:
        raise HTTPException(400, "Sube el DFT en .docx, .pdf o .md")
    subidos = await _leer_anexos(adicionales)   # antes de crear el proyecto, por si alguno no se acepta
    p = Proyecto.crear(nombre.strip() or Path(archivo.filename).stem, analista)
    destino = await _guardar_subida(archivo, p.dir / "Documento" / Path(archivo.filename).name)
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
    destino = await _guardar_subida(archivo, p.dir / "TestSuit" / Path(archivo.filename).name)
    errores = testsuite.validar(destino)
    if errores:
        raise HTTPException(422, "La testsuite no tiene el formato esperado: " + "; ".join(errores))
    p.data.update(testsuite=destino.name, etapa="generado", ia_modo="importado")
    p.guardar()
    storage.sincronizar_archivo(destino)
    return p.resumen()


@app.get("/api/proyectos/{slug}")
def proyecto(slug: str):
    return _p(slug).resumen()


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
    return _documentos(_p(slug))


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
            p = _p(slug)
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
    p = _p(slug)
    if not _documentos(p)["puede_cancelar"]:
        raise HTTPException(409, "No hay una versión en preparación por cancelar")
    try:
        pipeline.cancelar_version(p)
    except PermissionError as e:
        raise HTTPException(423, f"Cierra el archivo {Path(e.filename or '').name}: está abierto en otro programa")
    return p.resumen()


@app.get("/api/proyectos/{slug}/version/{n}/{tipo}")
def descargar_version(slug: str, n: int, tipo: Literal["dft", "testsuite"]):
    p = _p(slug)
    carpeta = "Documento" if tipo == "dft" else "TestSuit"
    if n == versiones.numero(p) and not versiones.comparando(p):
        nombre, f = p.data.get(tipo), p.dir / carpeta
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
    p = _p(slug)
    _requiere(p, "generado")
    try:
        versiones.decidir(p, d.caso, d.accion, d.analista)
    except ValueError as e:
        raise HTTPException(409, str(e))
    except testsuite.ExcelAbierto as e:
        raise HTTPException(423, str(e))
    return p.resumen()


@app.get("/api/proyectos/{slug}/progreso")
def progreso(slug: str):
    _p(slug)
    return pipeline.progreso(slug)


@app.post("/api/proyectos/{slug}/manual")
async def manual(slug: str, archivo: UploadFile = File(...)):
    p = _p(slug)
    _requiere(p, "esperando_manual", "error")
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
    p = _p(slug)
    if tipo not in DESCARGAS:
        raise HTTPException(404)
    f = DESCARGAS[tipo](p)
    if f:
        storage.bajar(Path(f))
    if not f or not Path(f).exists():
        raise HTTPException(404, "Aún no existe ese archivo")
    return FileResponse(f, filename=Path(f).name)


@app.get("/api/proyectos/{slug}/archivo")
def archivo(slug: str, ruta: str):
    """Evidencias y reportes dentro de la carpeta del proyecto."""
    p = _p(slug)
    f = (p.dir / ruta).resolve()
    storage.bajar(f)
    if p.dir.resolve() not in f.parents or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, filename=f.name if f.suffix != ".html" else None)


@app.get("/api/proyectos/{slug}/video")
def video(slug: str, ruta: str):
    """Sirve un video desde la carpeta de evidencias del proyecto."""
    p = _p(slug)
    f = (p.dir / ruta).resolve()
    storage.bajar(f)
    if p.dir.resolve() not in f.parents or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, media_type="video/webm")


@app.get("/api/proyectos/{slug}/trace")
def trace(slug: str, ruta: str):
    """Sirve un trace (zip) desde la carpeta de evidencias del proyecto."""
    p = _p(slug)
    f = (p.dir / ruta).resolve()
    storage.bajar(f)
    if p.dir.resolve() not in f.parents or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, media_type="application/zip")


# ------------------------------------------------------------------ revisión y aprobación
@app.get("/api/proyectos/{slug}/casos")
def casos(slug: str):
    p = _p(slug)
    if not p.testsuite or not p.testsuite.exists():
        return []
    pend = datos_editor.casos_con_pendientes(p) if p.data.get("etapa") == "automatizado" else {}
    return [c | {"pendientes": pend.get(c["caso"], [])} for c in testsuite.leer_casos(p.testsuite)]


@app.get("/api/proyectos/{slug}/observaciones")
def observaciones(slug: str):
    p = _p(slug)
    return testsuite.leer_observaciones_dft(p.testsuite) if p.testsuite else []


class ObsCaso(BaseModel):
    caso: str
    texto: str
    tipo: str = "Observación"
    analista: str


@app.post("/api/proyectos/{slug}/observacion-caso")
def observacion_caso(slug: str, o: ObsCaso):
    p = _p(slug)
    if not o.texto.strip():
        raise HTTPException(400, "Escribe la observación")
    linea = testsuite.linea_obs(f"{o.texto.strip()} ({o.analista})", o.tipo)
    with lock(slug):
        try:
            testsuite.modificar(p.testsuite, {o.caso: {"+obs": linea}})
            storage.sincronizar_archivo(p.testsuite)
        except testsuite.ExcelAbierto as e:
            raise HTTPException(423, str(e))
    return {"ok": True, "linea": linea}


class ObsDft(BaseModel):
    n: int
    estado: str
    texto: str
    analista: str


@app.post("/api/proyectos/{slug}/observacion-dft")
def observacion_dft(slug: str, o: ObsDft):
    p = _p(slug)
    linea = testsuite.linea_obs(f"{o.texto.strip()} ({o.analista})", "Levantada" if o.estado == "Levantada" else "Seguimiento")
    with lock(slug):
        testsuite.observacion_dft(p.testsuite, o.n, o.estado, linea)
        storage.sincronizar_archivo(p.testsuite)
    return {"ok": True, "linea": linea}


@app.post("/api/proyectos/{slug}/testsuite")
async def subir_revisada(slug: str, analista: str = Form(...), archivo: UploadFile = File(...)):
    """El analista sube la testsuite revisada en Excel: se valida y se guarda con respaldo."""
    p = _p(slug)
    tmp = p.dir / "TestSuit" / "~subida.xlsx"
    await _guardar_subida(archivo, tmp)
    errores = testsuite.validar(tmp)
    if errores:
        tmp.unlink(missing_ok=True)
        raise HTTPException(422, "; ".join(errores))
    with lock(slug):
        testsuite._respaldo(p.testsuite)
        tmp.replace(p.testsuite)
        testsuite.escribir_aprobacion(p.testsuite, "-", analista, "Testsuite revisada subida a la app")
        storage.sincronizar_archivo(p.testsuite)
        if p.data["etapa"] in ("aprobado", "automatizado"):
            p.data.update(etapa="generado", aprobacion=None)
            p.guardar()
    return p.resumen()


class Aprobacion(BaseModel):
    analista_funcional: str
    registrado_por: str
    nota: str = ""
    acepta_abiertas: bool = False


@app.post("/api/proyectos/{slug}/aprobar")
def aprobar(slug: str, a: Aprobacion):
    p = _p(slug)
    _requiere(p, "generado", "aprobado", "automatizado")
    abiertas = [o for o in testsuite.leer_observaciones_dft(p.testsuite) if (o.get("estado") or "Abierta") == "Abierta"]
    if abiertas and not a.acepta_abiertas:
        raise HTTPException(409, f"Hay {len(abiertas)} observaciones del DFT abiertas: confírmalo para aprobar")
    por_decidir = versiones.por_decidir(p)
    if por_decidir:
        raise HTTPException(409, f"Decide en la sección 3 si se retiran o se mantienen: {', '.join(por_decidir[:10])}")
    if not a.analista_funcional.strip():
        raise HTTPException(400, "Indica el analista funcional que aprueba")
    nota = a.nota or (f"Aprobada con {len(abiertas)} observaciones abiertas" if abiertas else "Aprobada")
    with lock(slug):
        testsuite.escribir_aprobacion(p.testsuite, a.analista_funcional, a.registrado_por, nota)
        storage.sincronizar_archivo(p.testsuite)
        p.data.update(etapa="aprobado", aprobacion={"analista_funcional": a.analista_funcional,
                                                    "registrado_por": a.registrado_por, "fecha": hoy(), "nota": nota})
        p.guardar()
    return p.resumen()


# ------------------------------------------------------------------ automatización y ejecución
@app.post("/api/proyectos/{slug}/automatizar")
def automatizar(slug: str):
    p = _p(slug)
    _requiere(p, "aprobado", "automatizado")
    logs = []
    with lock(slug):
        try:
            res = automatizacion.generar(p, logs.append)
        except testsuite.ExcelAbierto as e:
            raise HTTPException(423, str(e))
        storage.subir(p.dir / "casos")
        storage.sincronizar_archivo(p.testsuite)
        p.data.update(etapa="automatizado", automatizacion=res)
        p.guardar()
    return res


@app.get("/api/proyectos/{slug}/automatizacion")
def estado_automatizacion(slug: str):
    return _p(slug).data.get("automatizacion") or {}


@app.get("/api/proyectos/{slug}/datos-prueba")
def datos_prueba(slug: str):
    p = _p(slug)
    _requiere(p, "automatizado")
    return datos_editor.resumen(p)


class Dato(BaseModel):
    identificador: str = ""
    consulta: str = ""
    campos: dict[str, str] = {}
    analista: str


@app.put("/api/proyectos/{slug}/datos-prueba/dato/{nombre}")
def guardar_dato(slug: str, nombre: str, d: Dato):
    p = _p(slug)
    _requiere(p, "automatizado")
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
    p = _p(slug)
    _requiere(p, "automatizado")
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
    p = _p(slug)
    destino = a.asignado or a.analista
    with lock(slug):
        testsuite.modificar(p.testsuite, {c: {"Asignado": destino or None} for c in a.casos})
        storage.sincronizar_archivo(p.testsuite)
    return {"ok": True}


class Ejecutar(BaseModel):
    casos: list[str]
    analista: str
    video: bool = False
    demo: bool = False
    credenciales: dict | None = None


@app.post("/api/proyectos/{slug}/ejecutar")
def ejecutar(slug: str, e: Ejecutar):
    p = _p(slug)
    _requiere(p, "aprobado", "automatizado")
    if not e.casos:
        raise HTTPException(400, "Selecciona al menos un caso")
    if ejecucion.CREDENCIALES_SOLO_RUNNER and e.credenciales:
        raise HTTPException(400, "Configura las credenciales de WincoreH y BD en el runner local.")
    auto = {c["caso"]: c["automatizado"] for c in testsuite.leer_casos(p.testsuite)}
    no_auto = [c for c in e.casos if auto.get(c) != "Si"]
    if no_auto:
        raise HTTPException(409, f"Estos casos aún no tienen todos sus pasos programados: {', '.join(no_auto[:10])}")
    cred = {k: v for k, v in (e.credenciales or {}).items()
            if k in ("BASE_URL", "APP_USER", "APP_PASSWORD", "DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD")} or None
    if cred:
        p.data["credenciales"] = cred
        p.guardar()
    t = ejecucion.crear(p, e.casos, e.analista, e.video, e.demo, cred)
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
    p = _p(slug)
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
def _token(x_runner_token: str | None):
    if RUNNER_TOKEN and x_runner_token != RUNNER_TOKEN:
        raise HTTPException(401, "Token de runner inválido")


@app.get("/api/runner/siguiente")
def runner_siguiente(analista: str = "", runner: str = "", x_runner_token: str | None = Header(None)):
    _token(x_runner_token)
    t = ejecucion.siguiente_para(analista, runner)
    if not t:
        return Response(status_code=204)
    return {k: t[k] for k in ("id", "slug", "proyecto", "casos", "video", "demo", "fecha_dir")} | {"credenciales": t.get("credenciales")}


@app.get("/api/runner/paquete/{slug}")
def runner_paquete(slug: str, x_runner_token: str | None = Header(None)):
    _token(x_runner_token)
    return Response(ejecucion.paquete(_p(slug)), media_type="application/zip")


@app.get("/api/runner/{tid}/control")
def runner_control(tid: str, en_pausa: bool = False, x_runner_token: str | None = Header(None)):
    _token(x_runner_token)
    if tid not in ejecucion.TRABAJOS:
        raise HTTPException(404)
    return {"orden": ejecucion.orden_para_runner(tid, en_pausa)}


@app.post("/api/runner/{tid}/log")
async def runner_log(tid: str, request: Request, x_runner_token: str | None = Header(None)):
    _token(x_runner_token)
    for l in (await request.json()).get("lineas", []):
        ejecucion.log(tid, l)
    return {"ok": True}


@app.post("/api/runner/{tid}/resultado")
async def runner_resultado(tid: str, request: Request, x_runner_token: str | None = Header(None)):
    _token(x_runner_token)
    if tid not in ejecucion.TRABAJOS:
        raise HTTPException(404)
    ejecucion.aplicar_resultado(tid, await request.json())
    return {"ok": True}


@app.post("/api/runner/{tid}/fin")
async def runner_fin(tid: str, request: Request, x_runner_token: str | None = Header(None)):
    _token(x_runner_token)
    ejecucion.finalizar(tid, await request.json())
    return {"ok": True}
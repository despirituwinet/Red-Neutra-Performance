"""Rutas de GitHub. Las credenciales guardadas pertenecen al usuario autenticado."""
from __future__ import annotations

import json
import re
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Path as Param, Query, Request, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, SecretStr

from app import acceso, github_credenciales as credenciales, github_qa as qa, permisos, storage
from app import github_testsuites as adjuntas
from app.estado import Proyecto, lock

def proteger_accion(request: Request):
    # El encabezado exige una petición de la app y bloquea formularios de otros orígenes.
    if request.method in ("POST", "PUT", "DELETE") and not (
        request.headers.get("authorization") or request.headers.get("x-qa-github") == "1"
    ):
        raise HTTPException(403, "Abre el panel de GitHub para realizar esta acción.")


router = APIRouter(prefix="/api/github", tags=["GitHub"], dependencies=[Depends(proteger_accion)])
_bearer = HTTPBearer(auto_error=False)
Owner = Annotated[str, Param(pattern=r"^[\w-]{1,100}$")]
Repositorio = Annotated[str, Param(pattern=r"^[A-Za-z0-9_.-]{1,100}$")]
Numero = Annotated[int, Param(gt=0)]
MAX_EXCEL = 25 * 1024 * 1024
MAX_PNG = 8 * 1024 * 1024
RUTA = "/repositorios/{owner}/{repo}"
EVIDENCIA = re.compile(r"https://[^\s<>)\]]+(?:/releases/download/|/user-attachments/|\.(?:png|jpe?g|pdf|docx|xlsx)\b)|"
                       r"https://(?:github\.com/(?:user-attachments|[^/\s]+/[^/\s]+/files)/|user-images\.githubusercontent\.com/)",
                       re.I)


UsuarioQA = Annotated[dict, Depends(acceso.usuario_actual)]


def _cliente_git(token: str) -> httpx.Client:
    if not re.fullmatch(r"[A-Za-z0-9_.-]{10,300}", token):
        raise qa.ErrorGitHub("Ingresa un token personal de GitHub válido.", 401)
    return httpx.Client(
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2026-03-10"},
        timeout=httpx.Timeout(20, read=45), follow_redirects=False,
    )


def con_github(u: UsuarioQA, auth: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]):
    try:
        token = auth.credentials if auth else credenciales.token_activo(u["usuario"])
        with _cliente_git(token) as cliente:
            yield qa.GitHub(cliente)
    except qa.ErrorGitHub as e:
        raise HTTPException(e.estado, str(e)) from None
    except credenciales.ErrorCredencial as e:
        raise HTTPException(503, str(e)) from None


GH = Annotated[qa.GitHub, Depends(con_github)]


class TokenGithub(BaseModel):
    token: SecretStr


@router.get("/credencial")
def estado_credencial(u: UsuarioQA):
    try:
        return {"guardado": credenciales.existe(u["usuario"])}
    except credenciales.ErrorCredencial as e:
        raise HTTPException(503, str(e)) from None


@router.put("/credencial")
def guardar_credencial(u: UsuarioQA, cuerpo: TokenGithub):
    token = cuerpo.token.get_secret_value().strip()
    try:
        with _cliente_git(token) as cliente:
            qa.GitHub(cliente).enviar("GET", "/user")
        credenciales.guardar(u["usuario"], token)
        return {"guardado": True}
    except qa.ErrorGitHub as e:
        raise HTTPException(e.estado, str(e)) from None
    except credenciales.ErrorCredencial as e:
        raise HTTPException(503, str(e)) from None


@router.delete("/credencial")
def borrar_credencial(u: UsuarioQA):
    try:
        credenciales.borrar(u["usuario"])
        return {"guardado": False}
    except credenciales.ErrorCredencial as e:
        raise HTTPException(503, str(e)) from None


def repo_api(owner: str, repo: str) -> str:
    if repo in (".", ".."):
        raise qa.ErrorGitHub("Selecciona un repositorio válido.", 422)
    return f"/repos/{owner}/{repo}"


@router.get("/repositorios")
def repositorios(gh: GH):
    return sorted((r["full_name"] for r in gh.repositorios_cuenta()), key=str.casefold)


@router.get("/catalogo-repositorios")
def catalogo_repositorios(gh: GH,
                          organizacion: Annotated[str, Query(pattern=r"^(?:[A-Za-z0-9][A-Za-z0-9-]{0,38})?$")] = ""):
    return gh.catalogo_repositorios(organizacion)


def _opciones_proyectos(proyectos):
    return [{"numero": p["number"], "titulo": p["title"], "cerrado": p["closed"],
             "repos": [r["nameWithOwner"] for r in p["repositories"]["nodes"] if r]}
            for p in proyectos]


@router.get("/proyectos/propietarios/{owner}")
def proyectos_del_propietario(owner: Owner, gh: GH, tipo: Literal["organizacion", "usuario"] = "organizacion"):
    return _opciones_proyectos(gh.proyectos_del_propietario(owner, tipo))


@router.get(RUTA + "/contexto")
def contexto(owner: Owner, repo: Repositorio, gh: GH):
    ruta = repo_api(owner, repo)
    proyectos = _opciones_proyectos(gh.proyectos(owner, repo))
    releases = [{"id": r["id"], "nombre": r["name"] or r["tag_name"], "tag": r["tag_name"], "borrador": r["draft"]}
                for r in gh.paginas(f"{ruta}/releases")]
    return {"proyectos": proyectos, "releases": releases}


@router.get(RUTA + "/proyectos/{numero}")
def tablero(owner: Owner, repo: Repositorio, numero: Numero, gh: GH):
    repo_api(owner, repo)
    datos = gh.tablero(owner, repo, numero)
    campos = {qa.clave(c["name"]): [op["name"] for op in c.get("options", [])]
              for c in datos["campos"] if c.get("name")}
    return {"titulo": datos["titulo"], "issues": datos["issues"], "status": campos.get("status", []),
            "qa": campos.get("estadoqa", [])}


@router.get("/testsuite/{slug}")
def testsuite_local(slug: Annotated[str, Param(pattern=r"^[a-z0-9-]+$")], _gh: GH,
                    u: Annotated[dict, Depends(acceso.usuario_actual)]):
    if not permisos.ve_proyecto(u, slug):
        raise HTTPException(403, "No tienes acceso a este proyecto.")
    p = Proyecto(slug)
    archivo = p.testsuite if p.data else None
    if archivo:
        storage.bajar(archivo)
    if not archivo or not archivo.is_file():
        raise HTTPException(404, "Ese proyecto aún no tiene una testsuite disponible.")
    if archivo.stat().st_size > MAX_EXCEL:
        raise HTTPException(413, "La testsuite supera 25 MB.")
    return qa.leer_excel(archivo.read_bytes(), archivo.suffix.lower())


def _excel_subido(archivo: UploadFile) -> tuple[str, str, bytes]:
    nombre = (archivo.filename or "").replace("\\", "/").split("/")[-1]
    extension = Path(nombre).suffix.lower()
    if extension not in (".xlsx", ".xls"):
        raise HTTPException(422, "Selecciona un Excel .xlsx o .xls.")
    contenido = archivo.file.read(MAX_EXCEL + 1)
    if len(contenido) > MAX_EXCEL:
        raise HTTPException(413, "La testsuite supera 25 MB.")
    return nombre, extension, contenido


@router.post("/testsuite")
def testsuite_subida(_gh: GH, archivo: UploadFile = File(...)):
    _, extension, contenido = _excel_subido(archivo)
    return qa.leer_excel(contenido, extension)


Adjunto = Annotated[str, Param(pattern=adjuntas.PATRON)]


@router.get("/testsuites-adjuntas")
def listar_adjuntas(u: UsuarioQA):
    try:
        return adjuntas.listar(u["usuario"])
    except qa.ErrorGitHub as exc:
        raise HTTPException(exc.estado, str(exc)) from None


@router.post("/testsuites-adjuntas")
def guardar_adjunta(u: UsuarioQA, archivo: UploadFile = File(...)):
    nombre, extension, contenido = _excel_subido(archivo)
    try:
        casos = qa.leer_excel(contenido, extension)
        datos = adjuntas.guardar(u["usuario"], nombre, extension, contenido)
        return {**datos, "casos": casos}
    except qa.ErrorGitHub as exc:
        raise HTTPException(exc.estado, str(exc)) from None


@router.get("/testsuites-adjuntas/{identificador}")
def leer_adjunta(identificador: Adjunto, u: UsuarioQA):
    try:
        contenido = adjuntas.leer(u["usuario"], identificador, MAX_EXCEL)
        return qa.leer_excel(contenido, Path(identificador).suffix)
    except qa.ErrorGitHub as exc:
        raise HTTPException(exc.estado, str(exc)) from None


@router.delete("/testsuites-adjuntas/{identificador}")
def quitar_adjunta(identificador: Adjunto, u: UsuarioQA):
    try:
        adjuntas.borrar(u["usuario"], identificador)
        return {"eliminada": True}
    except qa.ErrorGitHub as exc:
        raise HTTPException(exc.estado, str(exc)) from None


class CasoExcel(BaseModel):
    caso: str = Field(pattern=r"^CP\d{2}-\d{2,5}$")
    estado: str = Field(max_length=80)
    datos: dict[Literal["fecha inicio plan", "fecha fin plan", "fecha inicio real", "fecha fin real", "hora planificado"], str] = Field(default_factory=dict)


class Sincronizacion(BaseModel):
    casos: list[CasoExcel] = Field(max_length=5000)
    issues: list[int] = Field(max_length=5000)
    status: str = Field(min_length=1, max_length=150)
    qa: str = Field(min_length=1, max_length=150)
    version: str = Field(default="", pattern=r"^(?:|[a-f0-9]{64})$")


@router.post(RUTA + "/proyectos/{numero}/sincronizar")
def sincronizar(owner: Owner, repo: Repositorio, numero: Numero, cuerpo: Sincronizacion, gh: GH):
    repo_api(owner, repo)
    datos = gh.tablero(owner, repo, numero)
    cambios, avisos = qa.planificar(datos, [c.model_dump() for c in cuerpo.casos],
                                     set(cuerpo.issues), cuerpo.status, cuerpo.qa)
    version = sha256(json.dumps(cambios, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    if not cuerpo.version:
        return {"version": version, "avisos": avisos,
                "cambios": [{k: v for k, v in c.items() if k != "input"} for c in cambios]}
    if cuerpo.version != version:
        raise HTTPException(409, "El tablero cambió desde la vista previa. Revisa los cambios antes de aplicarlos.")
    return {"resultados": qa.aplicar(gh, cambios), "avisos": avisos}


class AuditoriaEvidencias(BaseModel):
    issues: list[int] = Field(min_length=1, max_length=12)


@router.post(RUTA + "/auditar-evidencias")
def auditar_evidencias(owner: Owner, repo: Repositorio, cuerpo: AuditoriaEvidencias, gh: GH):
    ruta = repo_api(owner, repo)
    resultados = []
    for numero in dict.fromkeys(cuerpo.issues):
        if numero < 1:
            raise HTTPException(422, "El número de issue no es válido.")
        try:
            existe = any(EVIDENCIA.search(c.get("body") or "")
                         for c in gh.paginas(f"{ruta}/issues/{numero}/comments"))
            resultados.append({"numero": numero, "evidencia": existe})
        except qa.ErrorGitHub as e:
            resultados.append({"numero": numero, "evidencia": None, "error": str(e)})
    return resultados


def _release(gh: qa.GitHub, ruta: str, release_id: int) -> dict:
    if release_id:
        return gh.enviar("GET", f"{ruta}/releases/{release_id}").json()
    def buscar():
        return next((r for r in gh.paginas(f"{ruta}/releases")
                     if r["tag_name"] == qa.BORRADOR and r["draft"]), None)
    release = buscar()
    if release:
        return release
    try:
        return gh.enviar("POST", f"{ruta}/releases", json={"tag_name": qa.BORRADOR,
                         "name": "Evidencias QA", "draft": True, "prerelease": True}).json()
    except qa.ErrorGitHub as e:
        if e.estado == 422:
            release = buscar()
            if release:
                return release
        raise


def _leer_imagenes(archivos: list[UploadFile], caso: str) -> dict[str, bytes]:
    if not 1 <= len(archivos) <= 50:
        raise qa.ErrorGitHub("Sube entre 1 y 50 imágenes por caso.", 422)
    imagenes = {}
    total = 0
    for archivo in archivos:
        original = (archivo.filename or "").replace("\\", "/").split("/")[-1]
        imagen = archivo.file.read(MAX_PNG + 1)
        total += len(imagen)
        if len(imagen) > MAX_PNG or total > 40 * 1024 * 1024:
            raise qa.ErrorGitHub("El límite es de 8 MB por PNG y 40 MB por caso.", 413)
        if not original.lower().endswith(".png") or not imagen.startswith(qa.PNG):
            raise qa.ErrorGitHub("La carpeta debe contener imágenes PNG válidas.", 422)
        nombre = re.sub(r"[^A-Za-z0-9_-]+", "-", original[:-4]).strip("-")[:65] or "evidencia"
        huella = sha256(imagen).hexdigest()[:12]
        imagenes[f"{caso}--{nombre}--{huella}.png"] = imagen
    return imagenes


def _subir_imagen(gh: qa.GitHub, ruta: str, id_release: int, nombre: str, imagen: bytes) -> str:
    destino = f"https://uploads.github.com{ruta}/releases/{id_release}/assets"
    try:
        r = gh.enviar("POST", destino, params={"name": nombre}, headers={"Content-Type": "image/png"},
                      content=imagen)
        return r.json()["browser_download_url"]
    except qa.ErrorGitHub as e:
        if e.estado == 422:
            for a in gh.paginas(f"{ruta}/releases/{id_release}/assets"):
                if a["name"] == nombre and a.get("state") == "uploaded":
                    return a["browser_download_url"]
        raise


@router.post(RUTA + "/issues/{numero}/evidencias")
def subir_evidencias(owner: Owner, repo: Repositorio, numero: Numero, gh: GH,
                     caso: str = Form(pattern=r"^CP\d{2}-\d{2,5}$"), release_id: int = Form(ge=0),
                     archivos: list[UploadFile] = File(...)):
    ruta = repo_api(owner, repo)
    imagenes = _leer_imagenes(archivos, caso)
    issue = gh.enviar("GET", f"{ruta}/issues/{numero}").json()
    if issue.get("pull_request") or caso != qa.codigo_cp(issue["title"]):
        raise HTTPException(409, "El issue seleccionado ya no coincide con el código del caso.")
    with lock(f"github-evidencias-{owner.lower()}/{repo.lower()}"):
        release = _release(gh, ruta, release_id)
        id_release = release["id"]
        existentes = {a["name"]: a["browser_download_url"] for a in gh.paginas(f"{ruta}/releases/{id_release}/assets")
                      if a.get("state") == "uploaded"}
        enlaces = []
        for nombre, imagen in sorted(imagenes.items()):
            url = existentes.get(nombre) or _subir_imagen(gh, ruta, id_release, nombre, imagen)
            destino = urlsplit(url)
            if destino.scheme != "https" or destino.hostname != "github.com":
                raise qa.ErrorGitHub("GitHub devolvió un enlace de evidencia inesperado.")
            enlaces.append(url)
        huella = sha256("\n".join(enlaces).encode()).hexdigest()
        marca = f"<!-- qa-evidencias:{huella} -->"
        comentarios = f"{ruta}/issues/{numero}/comments"
        publicado = not any(marca in (c.get("body") or "") for c in gh.paginas(comentarios))
        if publicado:
            vistas = "\n\n".join(f"[![Evidencia {i}](<{url}>)](<{url}>)" for i, url in enumerate(enlaces, 1))
            gh.enviar("POST", comentarios, json={"body": f"Evidencias de {caso}\n\n{vistas}\n\n{marca}"})
    return {"imagenes": len(enlaces), "comentario_publicado": publicado, "release": release["tag_name"]}

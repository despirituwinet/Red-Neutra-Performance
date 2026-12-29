"""Ingreso, sesión y usuarios.

Los usuarios viven en config/usuarios.json (fuera de Git) y de cada clave solo se guarda su hash.
Crear o cambiar un usuario desde la consola:  python -m app.acceso <usuario> "<Nombre>" <rol>
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import time
from pathlib import Path
from threading import RLock

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from app import permisos
from app.estado import Proyecto, analista_actual

ARCHIVO = Path(__file__).resolve().parent.parent / "config" / "usuarios.json"
COOKIE = "qa_sesion"
DURACION_S = 12 * 3600
MIN_CLAVE = 10
MAX_FALLOS, ESPERA_S = 5, 60
_LOCK = RLock()
_SESIONES: dict[str, tuple[str, float]] = {}   # hash del token -> (usuario, vencimiento)
_FALLOS: dict[str, tuple[int, float]] = {}     # usuario -> (fallos seguidos, último intento)


# ------------------------------------------------------------------ claves y archivo
def cifrar(clave: str, sal: str = "") -> str:
    sal = sal or secrets.token_hex(16)
    return f"{sal}${hashlib.scrypt(clave.encode(), salt=bytes.fromhex(sal), n=2**14, r=8, p=1).hex()}"


_SIN_USUARIO = cifrar(secrets.token_hex(8))    # iguala el tiempo de respuesta si el usuario no existe


def _coincide(clave: str, guardada: str) -> bool:
    return hmac.compare_digest(cifrar(clave, guardada.partition("$")[0]), guardada)


def leer() -> dict[str, dict]:
    with _LOCK:
        return json.loads(ARCHIVO.read_text(encoding="utf-8")) if ARCHIVO.exists() else {}


def guardar(usuario: str, **cambios):
    with _LOCK:
        todos = leer()
        todos[usuario] = todos.get(usuario, {}) | cambios
        ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
        tmp = ARCHIVO.with_suffix(".tmp")
        tmp.write_text(json.dumps(todos, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(ARCHIVO)


# ------------------------------------------------------------------ sesión
def _huella(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _cerrar_sesiones(usuario: str):
    with _LOCK:
        for k in [k for k, (u, _) in _SESIONES.items() if u == usuario]:
            del _SESIONES[k]


def de_la_sesion(request: Request) -> dict | None:
    """Usuario que inició sesión, o None."""
    k = _huella(request.cookies.get(COOKIE, ""))
    usuario, vence = _SESIONES.get(k, ("", 0))
    if vence < time.time():
        _SESIONES.pop(k, None)
        return None
    datos = leer().get(usuario)
    if not datos or not datos.get("activo"):
        return None
    # Quien tiene acceso total es también analista: firma con su usuario de GitHub (config/analistas.yaml).
    analista = analista_actual(datos["nombre"]) if permisos.acceso_total(datos["rol"]) else datos["nombre"]
    return {"usuario": usuario, "nombre": datos["nombre"], "analista": analista, "rol": datos["rol"],
            "temporal": bool(datos.get("temporal")), "secciones": permisos.secciones(datos["rol"])}


async def filtro(request: Request, call_next):
    """Nada responde sin sesión, salvo la pantalla de ingreso y el runner, que usa su propio token."""
    metodo, ruta = request.method, request.scope["path"]
    if ruta == "/login" or ruta.startswith(("/static/", "/api/runner/")) or (metodo, ruta) == ("POST", "/api/sesion"):
        return await call_next(request)
    u = de_la_sesion(request)
    propia = ruta in ("/api/sesion", "/api/sesion/clave")
    if not u or (u["temporal"] and not propia):
        if ruta.startswith("/api/"):
            return JSONResponse({"detail": "Inicia sesión para continuar"}, 401)
        return RedirectResponse("/login", 303)
    if ruta != "/" and not propia and not permisos.permite(u["rol"], metodo, ruta):
        return JSONResponse({"detail": "Tu usuario no tiene acceso a esta opción"}, 403)
    slug = permisos.ruta_de_proyecto(ruta)
    if slug and not permisos.ve_proyecto(u, slug):
        return JSONResponse({"detail": "No tienes acceso a este proyecto"}, 403)
    request.state.usuario = u
    respuesta = await call_next(request)
    respuesta.headers.setdefault("Cache-Control", "no-store")
    return respuesta


def usuario_actual(request: Request) -> dict:
    return request.state.usuario


# ------------------------------------------------------------------ rutas
rutas = APIRouter()


class Ingreso(BaseModel):
    usuario: str
    clave: str = Field(repr=False)


@rutas.post("/api/sesion")
def ingresar(i: Ingreso, request: Request, response: Response):
    usuario = i.usuario.strip().lower()
    with _LOCK:
        fallos, ultimo = _FALLOS.get(usuario, (0, 0))
        if fallos >= MAX_FALLOS and time.time() - ultimo < ESPERA_S:
            raise HTTPException(429, "Demasiados intentos. Espera un minuto y vuelve a probar.")
        datos = leer().get(usuario) or {}
        if not (_coincide(i.clave, datos.get("clave") or _SIN_USUARIO) and datos.get("activo")):
            if len(_FALLOS) > 1000:
                _FALLOS.clear()
            _FALLOS[usuario] = (fallos + 1, time.time())
            raise HTTPException(401, "Usuario o contraseña incorrectos.")
        _FALLOS.pop(usuario, None)
        for k in [k for k, (_, vence) in _SESIONES.items() if vence < time.time()]:
            del _SESIONES[k]
        token = secrets.token_urlsafe(32)
        _SESIONES[_huella(token)] = (usuario, time.time() + DURACION_S)
    response.set_cookie(COOKIE, token, max_age=DURACION_S, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https")
    return {"temporal": bool(datos.get("temporal"))}


@rutas.delete("/api/sesion")
def salir(request: Request, response: Response):
    _SESIONES.pop(_huella(request.cookies.get(COOKIE, "")), None)
    response.delete_cookie(COOKIE)
    return {"ok": True}


class ClaveNueva(BaseModel):
    clave: str = Field(repr=False)


@rutas.post("/api/sesion/clave")
def cambiar_clave(c: ClaveNueva, u: dict = Depends(usuario_actual)):
    if not u["temporal"]:
        raise HTTPException(409, "Pide una contraseña temporal para cambiar la tuya")
    if len(c.clave) < MIN_CLAVE:
        raise HTTPException(422, f"Usa al menos {MIN_CLAVE} caracteres.")
    guardar(u["usuario"], clave=cifrar(c.clave), temporal=False)
    return {"ok": True}


@rutas.get("/api/usuarios")
def usuarios():
    return {"roles": {k: v["nombre"] for k, v in permisos.ROLES.items()},
            "proyectos": [{"slug": p.slug, "nombre": p.data["nombre"], "codigo": p.data.get("codigo", ""),
                           "usuarios": permisos.usuarios_de(p.slug)} for p in Proyecto.todos()],
            "usuarios": [{"usuario": k, "total": permisos.acceso_total(d["rol"])} | {c: d.get(c) for c in ("nombre", "rol", "activo", "temporal")}
                         for k, d in leer().items()]}


class UsuarioNuevo(BaseModel):
    usuario: str
    nombre: str
    rol: str


@rutas.post("/api/usuarios")
def crear_usuario(n: UsuarioNuevo):
    usuario = n.usuario.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,40}", usuario):
        raise HTTPException(422, "El usuario debe tener de 3 a 40 letras o números, sin espacios ni tildes")
    if not n.nombre.strip() or n.rol not in permisos.ROLES:
        raise HTTPException(422, "Completa el nombre y el tipo de acceso")
    with _LOCK:
        if usuario in leer():
            raise HTTPException(409, "Ese usuario ya existe")
        clave = secrets.token_urlsafe(9)
        guardar(usuario, nombre=n.nombre.strip(), rol=n.rol, clave=cifrar(clave), activo=True, temporal=True)
    return {"usuario": usuario, "temporal": clave}


class CambioUsuario(BaseModel):
    accion: str


@rutas.post("/api/usuarios/{usuario}")
def cambiar_usuario(usuario: str, c: CambioUsuario, u: dict = Depends(usuario_actual)):
    if usuario not in leer():
        raise HTTPException(404, "Usuario no encontrado")
    if usuario == u["usuario"]:
        raise HTTPException(409, "No puedes cambiar tu propio usuario desde aquí")
    if c.accion == "clave":
        clave = secrets.token_urlsafe(9)
        guardar(usuario, clave=cifrar(clave), temporal=True)
        _cerrar_sesiones(usuario)
        return {"usuario": usuario, "temporal": clave}
    if c.accion not in ("activar", "desactivar"):
        raise HTTPException(422, "Acción no válida")
    guardar(usuario, activo=c.accion == "activar")
    _cerrar_sesiones(usuario)
    return {"ok": True}


class ProyectosUsuario(BaseModel):
    proyectos: list[str]


@rutas.put("/api/usuarios/{usuario}/proyectos")
def proyectos_usuario(usuario: str, c: ProyectosUsuario):
    datos = leer().get(usuario)
    if not datos:
        raise HTTPException(404, "Usuario no encontrado")
    if permisos.acceso_total(datos["rol"]):
        raise HTTPException(409, "Este usuario tiene acceso total: ya ve todos los proyectos")
    permisos.dar_proyectos(usuario, set(c.proyectos))
    return {"ok": True}


if __name__ == "__main__":
    import getpass
    import sys
    if len(sys.argv) != 4 or sys.argv[3] not in permisos.ROLES:
        sys.exit(f'Uso: python -m app.acceso <usuario> "<Nombre>" <{"|".join(permisos.ROLES)}>')
    clave_nueva = getpass.getpass("Contraseña: ")
    if not clave_nueva:
        sys.exit("La contraseña no puede estar vacía")
    guardar(sys.argv[1].lower(), nombre=sys.argv[2], rol=sys.argv[3], clave=cifrar(clave_nueva), activo=True, temporal=False)
    print(f"Usuario {sys.argv[1].lower()} guardado.")

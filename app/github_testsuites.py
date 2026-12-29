"""Biblioteca local de Excel adjuntos al panel de GitHub por usuario de QA."""
from __future__ import annotations

import base64
import re
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from app import storage
from app.github_qa import ErrorGitHub

CARPETA = storage.RAIZ / "datos" / "github_testsuites"
PATRON = r"^[a-f0-9]{64}\.[a-zA-Z0-9_-]{1,160}\.xlsx?$"


def _directorio(usuario: str) -> Path:
    return CARPETA / sha256(usuario.encode()).hexdigest()


def _ruta(usuario: str, identificador: str) -> Path:
    if not re.fullmatch(PATRON, identificador):
        raise ErrorGitHub("Identificador de testsuite inválido.", 422)
    return _directorio(usuario) / identificador


def _datos(identificador: str) -> dict:
    _, nombre, extension = identificador.split(".")
    nombre = base64.urlsafe_b64decode(nombre + "=" * (-len(nombre) % 4)).decode("utf-8")
    return {"id": identificador, "nombre": f"{nombre}.{extension}"}


def listar(usuario: str) -> list[dict]:
    try:
        adjuntas = [_datos(p.name) for p in _directorio(usuario).glob("*")
                    if re.fullmatch(PATRON, p.name) and p.is_file()]
    except (OSError, ValueError):
        raise ErrorGitHub("No se pudieron consultar las testsuites guardadas.", 503) from None
    return sorted(adjuntas, key=lambda a: (a["nombre"].casefold(), a["id"]))


def guardar(usuario: str, nombre: str, extension: str, contenido: bytes) -> dict:
    base = nombre[:-len(extension)]
    base = re.sub(r"[\x00-\x1f\x7f]", "", base).strip() or "testsuite"
    base = base.encode("utf-8")[:120].decode("utf-8", errors="ignore")
    etiqueta = base64.urlsafe_b64encode(base.encode()).decode().rstrip("=")
    identificador = f"{sha256(contenido).hexdigest()}.{etiqueta}{extension}"
    ruta = _ruta(usuario, identificador)
    temporal = None
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=ruta.parent, delete=False) as archivo:
            temporal = Path(archivo.name)
            archivo.write(contenido)
        temporal.replace(ruta)
    except OSError:
        raise ErrorGitHub("No se pudo guardar el Excel adjunto.", 503) from None
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)
    return _datos(identificador)


def leer(usuario: str, identificador: str, maximo: int) -> bytes:
    try:
        with _ruta(usuario, identificador).open("rb") as archivo:
            contenido = archivo.read(maximo + 1)
    except FileNotFoundError:
        raise ErrorGitHub("La testsuite adjunta ya no está disponible.", 404) from None
    except OSError:
        raise ErrorGitHub("No se pudo leer la testsuite guardada.", 503) from None
    if len(contenido) > maximo:
        raise ErrorGitHub("La testsuite supera 25 MB.", 413)
    return contenido


def borrar(usuario: str, identificador: str) -> None:
    try:
        _ruta(usuario, identificador).unlink(missing_ok=True)
    except OSError:
        raise ErrorGitHub("No se pudo quitar la testsuite guardada.", 503) from None

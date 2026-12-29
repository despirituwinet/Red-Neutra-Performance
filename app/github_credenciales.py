"""Credenciales individuales de GitHub en el almacén del servidor."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from cryptography.fernet import InvalidToken

from app import ia_config, storage

_CARPETA = storage.RAIZ / "config" / "github_tokens"


class ErrorCredencial(RuntimeError):
    pass


def _ruta(usuario: str):
    nombre = sha256(usuario.encode("utf-8")).hexdigest() + ".token"
    return _CARPETA / nombre


def _bucket():
    return storage._cli().storage.from_(storage.BUCKET)


def _objeto(ruta):
    return "config/github_tokens/" + ruta.name


def _leer_cifrado(usuario: str) -> bytes | None:
    ruta = _ruta(usuario)
    if not storage.nube():
        try:
            return ruta.read_bytes()
        except FileNotFoundError:
            return None
        except OSError:
            raise ErrorCredencial("No se pudo consultar el token guardado.") from None

    try:
        return _bucket().download(_objeto(ruta))
    except Exception as exc:
        estado = str(getattr(exc, "status", "") or getattr(exc, "status_code", ""))
        codigo = str(getattr(exc, "code", "")).casefold()
        if estado == "404" or codigo in ("not_found", "nosuchkey"):
            return None
        raise ErrorCredencial("No se pudo consultar el token guardado en el almacenamiento.") from None


def existe(usuario: str) -> bool:
    return _leer_cifrado(usuario) is not None


def token_activo(usuario: str) -> str:
    datos = _leer_cifrado(usuario)
    if datos is None:
        return ""
    try:
        texto = ia_config.cifrado_credenciales().decrypt(datos)
        propietario, token = texto.decode("utf-8").split("\n", 1)
        if propietario == usuario and token:
            return token
    except (InvalidToken, ValueError, OSError):
        pass
    raise ErrorCredencial("No se pudo leer el token guardado. Edita la conexión para reemplazarlo.")


def guardar(usuario: str, token: str) -> None:
    ruta = _ruta(usuario)
    try:
        cifrado = ia_config.cifrado_credenciales(crear=True)
        datos = cifrado.encrypt(f"{usuario}\n{token}".encode("utf-8"))
        if storage.nube():
            _bucket().upload(_objeto(ruta), datos, {"upsert": "true", "content-type": "application/octet-stream"})
            return

        ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = None
        try:
            with NamedTemporaryFile(dir=ruta.parent, delete=False) as archivo:
                temporal = Path(archivo.name)
                archivo.write(datos)
            temporal.replace(ruta)
        finally:
            if temporal:
                temporal.unlink(missing_ok=True)
    except Exception:
        raise ErrorCredencial("No se pudo guardar el token de GitHub.") from None


def borrar(usuario: str) -> None:
    ruta = _ruta(usuario)
    try:
        if storage.nube():
            _bucket().remove([_objeto(ruta)])
        ruta.unlink(missing_ok=True)
    except Exception:
        raise ErrorCredencial("No se pudo borrar el token de GitHub.") from None

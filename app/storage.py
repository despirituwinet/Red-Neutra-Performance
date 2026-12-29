"""Sincronización con Supabase Storage.

Modo nube: si SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY están definidas,
todos los archivos bajo `proyectos/` y `config/ia.json` se replican al bucket
`SUPABASE_BUCKET`. Modo local: no hace nada (todo queda en disco, como hoy).
"""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Iterable

RAIZ = Path(__file__).resolve().parent.parent
BUCKET = os.getenv("SUPABASE_BUCKET", "qa-automation").strip()
URL = os.getenv("SUPABASE_URL", "").strip()
KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
LOCK = threading.RLock()
_sync_hecho = False


def nube() -> bool:
    return bool(URL and KEY)


def _cli():
    from supabase import create_client
    return create_client(URL, KEY)


def _rel(local: Path) -> str:
    """Ruta relativa a la raíz del repo, en formato POSIX."""
    rel = local.resolve().relative_to(RAIZ).as_posix()
    return rel


def _bajar_archivo(cli, key: str, destino: Path) -> bool:
    if destino.exists():
        return True
    try:
        data = cli.storage.from_(BUCKET).download(key)
    except Exception:
        return False
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(data)
    return True


def _subir_archivo(cli, local: Path) -> None:
    if not local.exists() or not local.is_file():
        return
    key = _rel(local)
    with LOCK:
        try:
            cli.storage.from_(BUCKET).upload(key, str(local), {"upsert": "true"})
        except Exception:
            try:
                cli.storage.from_(BUCKET).update(key, str(local))
            except Exception:
                pass


def _listar_prefijo(cli, prefijo: str) -> list[dict]:
    """Lista recursiva de objetos bajo un prefijo."""
    salida: list[dict] = []
    pila = [prefijo.rstrip("/")]
    while pila:
        actual = pila.pop()
        try:
            items = cli.storage.from_(BUCKET).list(actual) or []
        except Exception:
            continue
        for it in items:
            nombre = it.get("name")
            if not nombre:
                continue
            key = f"{actual}/{nombre}" if actual else nombre
            # En Supabase Storage, los "directorios" aparecen sin id/metadata.
            if it.get("id") is None:
                pila.append(key)
            else:
                salida.append({"key": key, "size": it.get("metadata", {}).get("size")})
    return salida


def sincronizar(forzar: bool = False) -> None:
    """Baja todo el bucket a `proyectos/` y `config/ia.json` una vez al arrancar."""
    global _sync_hecho
    if not nube():
        return
    with LOCK:
        if _sync_hecho and not forzar:
            return
        _sync_hecho = True
    try:
        cli = _cli()
    except Exception:
        return
    for it in _listar_prefijo(cli, "proyectos"):
        destino = RAIZ / it["key"]
        _bajar_archivo(cli, it["key"], destino)
    # configuración de IA (si vive en el bucket)
    _bajar_archivo(cli, "config/ia.json", RAIZ / "config" / "ia.json")


def subir(local: Path | Iterable[Path]) -> None:
    """Sube uno o varios archivos/carpetas a Supabase (solo en modo nube)."""
    if not nube():
        return
    try:
        cli = _cli()
    except Exception:
        return
    if isinstance(local, (list, tuple, set)):
        for p in local:
            subir(p)
        return
    local = Path(local)
    if local.is_dir():
        for f in local.rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts:
                _subir_archivo(cli, f)
    else:
        _subir_archivo(cli, local)


def borrar(carpeta: Path) -> None:
    """Borra de la nube todo lo que hay en una carpeta. A diferencia de los demás, avisa si falla."""
    if not nube():
        return
    caja = _cli().storage.from_(BUCKET)
    pila = [_rel(carpeta)]
    while pila:
        actual = pila[-1]
        items = [i for i in caja.list(actual) or [] if i.get("name")]     # llega por páginas de 100
        archivos = [f"{actual}/{i['name']}" for i in items if i.get("id") is not None]
        carpetas = [f"{actual}/{i['name']}" for i in items if i.get("id") is None]
        if archivos and not caja.remove(archivos):
            raise RuntimeError("Supabase no borró los archivos")
        if carpetas:
            pila += carpetas
        elif not archivos:
            pila.pop()


def bajar(local: Path) -> bool:
    """Asegura que un archivo concreto esté en disco (lo baja del bucket si falta)."""
    if not nube() or local.exists():
        return local.exists()
    try:
        cli = _cli()
    except Exception:
        return False
    return _bajar_archivo(cli, _rel(local), local)


def sincronizar_archivo(local: Path) -> None:
    """Alias: sube un archivo concreto si existe."""
    if not nube() or not local.exists():
        return
    try:
        cli = _cli()
    except Exception:
        return
    _subir_archivo(cli, local)
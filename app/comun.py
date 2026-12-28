"""Utilidades que comparten los módulos de rutas."""
from __future__ import annotations

import re
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app import storage
from app.estado import Proyecto

MAX_MB = 50


def buscar(slug: str) -> Proyecto:
    if not re.fullmatch(r"[a-z0-9-]+", slug):
        raise HTTPException(404, "Proyecto no encontrado")
    p = Proyecto(slug)
    if not p.data:
        raise HTTPException(404, "Proyecto no encontrado")
    return p


def requiere(p: Proyecto, *etapas):
    if p.data.get("etapa") not in etapas:
        raise HTTPException(409, f"Acción no disponible en la etapa '{p.data.get('etapa')}'")


async def guardar_subida(f: UploadFile, destino: Path):
    datos = await f.read()
    if len(datos) > MAX_MB * 1024 * 1024:
        raise HTTPException(413, f"El archivo supera {MAX_MB} MB")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(datos)
    storage.sincronizar_archivo(destino)
    return destino

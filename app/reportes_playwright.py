"""Visor autenticado del reporte HTML de Playwright Test."""
from __future__ import annotations

import re
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse, Response

from app.estado import RAIZ, Proyecto

_UI = RAIZ / "node_modules" / "playwright-core" / "lib" / "vite"
_DATOS_HTML = re.compile(
    rb'<template id="playwrightReportBase64">data:application/zip;base64,([A-Za-z0-9+/=\r\n]+)</template>\s*\Z'
)
_ADJUNTO = re.compile(r"data/[a-f0-9]{40}(?:\.[a-zA-Z0-9]{1,12})?")
_TIPOS = {
    ".png": "image/png", ".jpeg": "image/jpeg", ".jpg": "image/jpeg",
    ".gif": "image/gif", ".webp": "image/webp", ".webm": "video/webm",
    ".mp4": "video/mp4", ".zip": "application/zip", ".txt": "text/plain",
    ".json": "application/json",
}


def servir(p: Proyecto, trabajo: dict, recurso: str):
    caso = trabajo["casos"][0]
    evidencias = p.dir / "Evidencias"
    if trabajo.get("demo") and trabajo.get("modo") == "servidor":
        evidencias /= "_demo"
    carpeta = (evidencias / caso / f"_playwright_{trabajo['id']}").resolve()
    indice = carpeta / "index.html"
    if not carpeta.is_relative_to(evidencias.resolve()) or not indice.is_file():
        raise HTTPException(404, "El reporte nativo de esta ejecución todavía no está disponible.")

    if recurso in ("", "index.html"):
        plantilla = _UI / "htmlReport" / "index.html"
        if not plantilla.is_file():
            raise HTTPException(503, "Instala las dependencias de Playwright Test para ver el reporte.")
        datos = _DATOS_HTML.search(indice.read_bytes())
        if not datos:
            raise HTTPException(422, "Playwright no completó el reporte de esta ejecución.")
        # Ejecutar solo la interfaz instalada de Playwright. Del reporte subido
        # se utiliza el bloque de datos, nunca su HTML o JavaScript.
        contenido = (plantilla.read_bytes() + b'<template id="playwrightReportBase64">'
                     b'data:application/zip;base64,' + datos[1] + b"</template>")
        return Response(contenido, media_type="text/html", headers={
            "Content-Security-Policy": "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' data: blob:; "
            "connect-src 'self' data: blob:; font-src 'self' data:; frame-src 'self'; worker-src 'self' blob:; "
            "base-uri 'none'; form-action 'none'",
            "X-Content-Type-Options": "nosniff",
        })

    if recurso in ("report.js", "report.css"):
        return _archivo(_UI / "htmlReport", recurso)

    if recurso.startswith("trace/"):
        return _archivo(_UI / "traceViewer", recurso.removeprefix("trace/"))

    if _ADJUNTO.fullmatch(recurso):
        tipo = _TIPOS.get(Path(recurso).suffix.lower(), "application/octet-stream")
        return _archivo(carpeta, recurso, tipo)

    raise HTTPException(404)


def _archivo(raiz: Path, recurso: str, tipo: str | None = None):
    archivo = (raiz / recurso).resolve()
    if not archivo.is_relative_to(raiz.resolve()) or not archivo.is_file():
        raise HTTPException(404)
    if archivo.suffix.lower() == ".js" and tipo is None:
        tipo = "text/javascript"
    return FileResponse(archivo, media_type=tipo, headers={"X-Content-Type-Options": "nosniff"})

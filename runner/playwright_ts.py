"""Entrada del runner Playwright Test y reporte compatible con el panel de QA."""
from __future__ import annotations

import re
import shutil
from html import escape
from pathlib import Path
from urllib.parse import quote, urlencode


def comando(raiz: Path, proyecto: Path, casos: list[str]) -> list[str]:
    cli = raiz / "node_modules" / "@playwright" / "test" / "cli.js"
    node = shutil.which("node")
    if not node or not cli.is_file():
        raise RuntimeError("Playwright Test requiere Node.js y npm ci en la carpeta del proyecto del runner.")
    config = proyecto / "casos" / "playwright" / "playwright.config.ts"
    if not config.is_file():
        raise RuntimeError("No se encontró la configuración TypeScript. Regenera la automatización desde el panel.")
    tags = "|".join("@" + re.escape(caso) for caso in casos)
    reporteros = "list,html,casos/playwright/fixtures/reporter.ts"
    return [node, str(cli), "test", "--config", str(config), "--reporter", reporteros,
            "--grep", rf"(?:^|\s)(?:{tags})(?:\s|$)"]


def guardar_reporte(reporte: Path, proyecto: Path, evidencias: Path, resultados: dict, seleccion: list[str]) -> None:
    slug = quote(proyecto.name, safe="")
    prefijo = "Evidencias/_demo" if evidencias.name == "_demo" else "Evidencias"
    etiquetas = {"PASS": "Passed", "FAIL": "Failed", "BLOQUEADO": "No se pudo ejecutar"}
    secciones = []
    for caso in seleccion:
        r = resultados.get(caso) or {}
        estado = etiquetas.get(r.get("estado"), "Sin resultado")
        titulo = escape(r.get("titulo") or caso)
        detalle = escape(r.get("causa") or "")
        pasos = "".join("<li>" + ("✓ " if paso["ok"] else "✗ ") + escape(paso["texto"]) + "</li>"
                        for paso in r.get("pasos", []))
        enlaces = []
        for valor in r.get("evidencias", []):
            archivo = Path(valor).name
            ruta = urlencode({"ruta": f"{prefijo}/{caso}/{archivo}"})
            tipo = "video" if archivo.endswith(".webm") else "trace" if archivo.endswith(".zip") else "archivo"
            url = escape(f"/api/proyectos/{slug}/{tipo}?{ruta}", quote=True)
            enlaces.append(f'<li><a href="{url}">{escape(archivo)}</a></li>')
        secciones.append(f"<section><h2>{titulo}</h2><p><strong>{estado}</strong> {detalle}</p>"
                        f"<ol>{pasos}</ol><ul>{''.join(enlaces)}</ul></section>")
    reporte.write_text(
        '<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        '<title>Reporte de Playwright Test</title><style>body{font:16px system-ui;color:#20392c;background:#f4f7f5;'
        'max-width:900px;margin:32px auto;padding:0 18px}section{background:white;border:1px solid #cddbd2;'
        'border-radius:12px;padding:12px 20px;margin:12px 0}h2{font-size:18px}a{color:#176245}</style>'
        '<h1>Reporte de Playwright Test</h1>' + "".join(secciones) + "</html>", encoding="utf-8",
    )

"""Generación de specs nativos de Playwright Test para un proyecto de QA."""
from __future__ import annotations

import json
import re
from pathlib import Path
from shutil import copyfile

from app.estado import RAIZ, Proyecto

MOTOR = "playwright-ts"
PLANTILLAS = RAIZ / "qa_core" / "playwright_ts"
def actualizar_plantillas(p: Proyecto) -> None:
    destino = p.dir / "casos" / "playwright"
    for origen in PLANTILLAS.rglob("*"):
        if not origen.is_file():
            continue
        relativo = origen.relative_to(PLANTILLAS)
        archivo = destino / relativo
        if relativo.as_posix() == "pages/ProyectoPage.ts" and archivo.exists():
            continue
        if archivo.is_file() and archivo.read_bytes() == origen.read_bytes():
            continue
        archivo.parent.mkdir(parents=True, exist_ok=True)
        temporal = archivo.with_name(archivo.name + ".tmp")
        copyfile(origen, temporal)
        temporal.replace(archivo)


def generar(p: Proyecto, por_rf: dict, titulos: dict) -> None:
    actualizar_plantillas(p)
    specs = p.dir / "casos" / "playwright" / "specs"
    specs.mkdir(parents=True, exist_ok=True)
    escritos: set[Path] = set()
    for rf, casos in por_rf.items():
        nombre = "generado-" + re.sub(r"[^a-z0-9-]+", "-", rf.lower()) + ".spec.ts"
        archivo = specs / nombre
        titulo = (rf + " · " + titulos.get(rf, "")).rstrip(" ·")
        contenido = ["// Generado desde la testsuite. Personaliza los selectores en pages/ProyectoPage.ts.",
                     "import { casoQA, test } from '../fixtures/caso';",
                     f"test.describe({json.dumps(titulo, ensure_ascii=False)}, () => {{"]
        for caso in casos:
            definicion = json.dumps(caso, ensure_ascii=False, indent=2)
            contenido.append("  casoQA(" + definicion.replace("\n", "\n  ") + ");")
        contenido.append("});")
        archivo.write_text("\n".join(contenido) + "\n", encoding="utf-8")
        escritos.add(archivo)
    for anterior in specs.glob("generado-*.spec.ts"):
        if anterior not in escritos:
            anterior.unlink()

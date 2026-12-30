"""Mapa de página: lee el JSON generado por el análisis de HTML y busca elementos."""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "")
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).lower().split())


class Mapa:
    def __init__(self, ruta: Path | str | None = None):
        self.ruta = Path(ruta) if ruta else None
        self.datos = {}
        if self.ruta and self.ruta.exists():
            self.datos = json.loads(self.ruta.read_text(encoding="utf-8"))

    def guardar(self):
        if not self.ruta:
            return
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.ruta.write_text(json.dumps(self.datos, ensure_ascii=False, indent=2), encoding="utf-8")

    def elementos(self) -> list[dict]:
        return self.datos.get("elementos", [])

    def buscar(self, texto: str, tipo: str | None = None) -> dict | None:
        objetivo = normalizar(texto)
        for el in self.elementos():
            if tipo and el.get("tipo") != tipo:
                continue
            if normalizar(el.get("texto", "")) == objetivo:
                return el
        return None

    def buscar_contiene(self, texto: str, tipo: str | None = None) -> dict | None:
        objetivo = normalizar(texto)
        for el in self.elementos():
            if tipo and el.get("tipo") != tipo:
                continue
            if objetivo in normalizar(el.get("texto", "")):
                return el
        return None

    def selector(self, texto: str) -> str | None:
        el = self.buscar(texto)
        return el.get("selector") if el else None
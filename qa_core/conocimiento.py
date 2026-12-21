"""Conocimiento reutilizable de cada proyecto (memoria para no re-descubrir).

Guarda en `proyectos/<slug>/casos/conocimiento.json` lo que ya se aprendió:
selectores, alias, particularidades del menú, tablas/columnas e IDs de BD.
No guarda credenciales, cookies ni resultados que deban recalcularse en cada
ejecución.

Uso:
    k = Conocimiento(settings.proyecto_dir)
    selector = k.obtener("web.controles.Vista.boton", "Vista por cliente")
    k.recordar("web.controles.Vista.boton", "Vista por cliente")
    k.guardar()
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


class Conocimiento:
    VERSION = 1

    def __init__(self, proyecto_dir: Path | str | None = None):
        self.ruta = (
            Path(proyecto_dir) / "casos" / "conocimiento.json"
            if proyecto_dir
            else None
        )
        self.datos = self._cargar()
        self._modificado = False

    def _cargar(self) -> dict[str, Any]:
        base: dict[str, Any] = {
            "version": self.VERSION,
            "actualizado": "",
            "web": {},
            "bd": {},
            "notas": [],
        }
        if self.ruta and self.ruta.exists():
            try:
                data = json.loads(self.ruta.read_text(encoding="utf-8"))
            except Exception:
                # Un archivo corrupto no debe tumbar la corrida. No se
                # sobrescribe hasta que el código decida guardar.
                return base
            if isinstance(data, dict):
                base.update(data)
        return base

    def obtener(self, ruta: str, default: Any = None) -> Any:
        """Lee una clave con notación de puntos: 'web.controles.Vista.boton'."""
        nodo: Any = self.datos
        for parte in str(ruta).split("."):
            if isinstance(nodo, dict) and parte in nodo:
                nodo = nodo[parte]
            else:
                return default
        return nodo

    def recordar(self, ruta: str, valor: Any) -> None:
        """Registra/actualiza una clave. Llama a guardar() para persistir."""
        partes = str(ruta).split(".")
        nodo = self.datos
        for parte in partes[:-1]:
            if not isinstance(nodo.get(parte), dict):
                nodo[parte] = {}
            nodo = nodo[parte]
        nodo[partes[-1]] = valor
        self._modificado = True

    def olvidar(self, ruta: str) -> bool:
        partes = str(ruta).split(".")
        nodo: Any = self.datos
        for parte in partes[:-1]:
            if not isinstance(nodo, dict) or parte not in nodo:
                return False
            nodo = nodo[parte]
        if isinstance(nodo, dict) and partes[-1] in nodo:
            del nodo[partes[-1]]
            self._modificado = True
            self.guardar()
            return True
        return False

    def guardar(self) -> None:
        if not self.ruta:
            return
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.datos["version"] = self.VERSION
        self.datos["actualizado"] = datetime.now().isoformat(timespec="seconds")
        temporal = self.ruta.with_suffix(".tmp")
        temporal.write_text(
            json.dumps(self.datos, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporal.replace(self.ruta)
        self._modificado = False

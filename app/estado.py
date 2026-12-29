"""Proyectos en disco: proyectos/<slug>/ con las carpetas del flujo y proyecto.json."""
from __future__ import annotations

import json
import os
import re
import threading
import unicodedata
from datetime import datetime
from pathlib import Path

import yaml

from app import storage

RAIZ = Path(__file__).resolve().parent.parent
WORKSPACE = Path(os.getenv("QA_WORKSPACE", RAIZ / "proyectos")).resolve()
CARPETAS = ["Documento", "Documentacion", "Evidencias", "Observaciones", "TestSuit",
            "casos/features", "casos/datos", "casos/sql", "tests"]
_locks: dict[str, threading.RLock] = {}
_glock = threading.Lock()
_sync_inicial = False


def _sync_inicio():
    global _sync_inicial
    if _sync_inicial:
        return
    _sync_inicial = True
    try:
        storage.sincronizar()
    except Exception:
        pass


def lock(slug: str) -> threading.RLock:
    with _glock:
        return _locks.setdefault(slug, threading.RLock())


def _config_analistas() -> dict:
    f = RAIZ / "config" / "analistas.yaml"
    return (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.exists() else {}


def analistas() -> list[str]:
    """Usuarios de GitHub de los analistas."""
    return [str(a) for a in _config_analistas().get("analistas") or []]


def nombres_anteriores() -> dict[str, str]:
    """Nombre usado antes (en minúsculas) -> usuario actual."""
    return {str(k).strip().lower(): str(v) for k, v in (_config_analistas().get("nombres_anteriores") or {}).items()}


def analista_actual(nombre: str) -> str:
    """Usuario de GitHub que corresponde a un nombre usado antes; cualquier otro valor queda igual."""
    return nombres_anteriores().get(str(nombre).strip().lower(), nombre)


def slugify(t: str) -> str:
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-").lower()[:60] or "proyecto"


def hoy() -> str:
    return datetime.now().strftime("%d/%m/%Y")


class Proyecto:
    def __init__(self, slug: str):
        _sync_inicio()
        self.slug = slug
        self.dir = WORKSPACE / slug
        self.archivo = self.dir / "proyecto.json"
        if not self.archivo.exists():
            storage.bajar(self.archivo)
        self.data: dict = json.loads(self.archivo.read_text(encoding="utf-8")) if self.archivo.exists() else {}

    # ------------------------------------------------------------ creación
    @classmethod
    def crear(cls, nombre: str, creado_por: str) -> "Proyecto":
        _sync_inicio()
        base = slugify(nombre)
        slug, i = base, 2
        while (WORKSPACE / slug).exists():
            slug, i = f"{base}-{i}", i + 1
        p = cls(slug)
        for c in CARPETAS:
            (p.dir / c).mkdir(parents=True, exist_ok=True)
        p.data = {"slug": slug, "nombre": nombre, "codigo": "", "creado": datetime.now().isoformat(timespec="seconds"),
                  "creado_por": creado_por, "etapa": "nuevo", "dft": "", "md": "", "testsuite": "",
                  "ia_modo": "", "aprobacion": None, "ejecuciones": []}
        p.guardar()
        return p

    @classmethod
    def todos(cls) -> list["Proyecto"]:
        _sync_inicio()
        if not WORKSPACE.exists():
            return []
        ps = [cls(d.name) for d in WORKSPACE.iterdir() if (d / "proyecto.json").exists()]
        return sorted(ps, key=lambda p: p.data.get("creado", ""), reverse=True)

    def guardar(self):
        with lock(self.slug):
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self.archivo.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.archivo)
            storage.sincronizar_archivo(self.archivo)

    def recargar(self):
        if not self.archivo.exists():
            storage.bajar(self.archivo)
        self.data = json.loads(self.archivo.read_text(encoding="utf-8"))

    # ------------------------------------------------------------ rutas
    @property
    def testsuite(self) -> Path | None:
        n = self.data.get("testsuite")
        return self.dir / "TestSuit" / n if n else None

    @property
    def analisis_json(self) -> Path:
        return self.dir / "Observaciones" / "analisis.json"

    def resumen(self) -> dict:
        d = self.data
        return {k: d.get(k) for k in ("slug", "nombre", "codigo", "creado", "creado_por", "etapa",
                                      "dft", "testsuite", "ia_modo", "aprobacion")} | {
            "motor": self.data.get("motor", ""), "version": d.get("version") or 1, "cambios": d.get("cambios"),
            "ejecuciones": d.get("ejecuciones", [])[-10:]}
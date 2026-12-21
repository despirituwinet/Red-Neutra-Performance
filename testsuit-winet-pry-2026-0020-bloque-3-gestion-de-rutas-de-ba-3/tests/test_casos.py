"""Generado por la app: enlaza los .feature de casos/features con pytest-bdd."""
from pathlib import Path

from pytest_bdd import scenarios

try:  # page object propio del proyecto (opcional): proyectos/<proyecto>/pages.py
    from pages import Pantalla  # noqa: F401
except ImportError:
    pass

scenarios(str(Path(__file__).resolve().parent.parent / "casos" / "features"))

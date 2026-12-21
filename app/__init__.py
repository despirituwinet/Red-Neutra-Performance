"""App web Gestión automatizada QA."""
import os as _os
from pathlib import Path as _Path

# Lee .env (solo las variables del servidor) antes de que los módulos tomen su configuración.
# Las credenciales de la aplicación y de la BD NO se leen aquí: las pide el runner.
_PERMITIDAS = {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "QA_MODELO", "QA_ESFUERZO",
               "QA_WORKSPACE", "QA_RUNNER_TOKEN", "QA_EJECUCION_SERVIDOR"}
_env = _Path(__file__).resolve().parent.parent / ".env"
if _env.exists():
    for _l in _env.read_text(encoding="utf-8-sig").splitlines():
        _k, _s, _v = _l.strip().partition("=")
        if _s and _k.strip() in _PERMITIDAS and _v.strip() and not _os.getenv(_k.strip()):
            _os.environ[_k.strip()] = _v.strip().strip('"').strip("'")

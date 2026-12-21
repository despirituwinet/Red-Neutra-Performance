"""Configuración de ejecución leída de variables de entorno. Nunca se guardan credenciales en archivos."""
import os
from dataclasses import dataclass
from pathlib import Path

MOCK = Path(__file__).parent / "mock" / "index.html"


@dataclass(frozen=True)
class Settings:
    base_url: str          # vacío => modo demo contra el mock local
    usuario: str
    clave: str
    trace_mode: str        # retain-on-failure (defecto) | on | off
    video_mode: str        # off (defecto) | on | retain-on-failure
    headless: bool
    browser_channel: str   # chrome | msedge | "" (chromium de Playwright)
    proyecto_dir: Path
    evidencias_dir: Path
    resultados_jsonl: Path | None

    @property
    def es_mock(self) -> bool:
        return not self.base_url

    @property
    def url_inicio(self) -> str:
        return self.base_url or MOCK.resolve().as_uri()


def load() -> Settings:
    base = os.getenv("BASE_URL", "").strip()
    proyecto = Path(os.getenv("QA_PROYECTO_DIR", ".")).resolve()
    res = os.getenv("QA_RESULTADOS")
    return Settings(
        base_url=base,
        usuario=os.getenv("APP_USER", "demo" if not base else ""),
        clave=os.getenv("APP_PASSWORD", "demo" if not base else ""),
        trace_mode=os.getenv("TRACE_MODE", "retain-on-failure"),
        video_mode=os.getenv("VIDEO_MODE", "off"),
        headless=os.getenv("HEADLESS", "1") != "0",
        browser_channel=os.getenv("BROWSER_CHANNEL", ""),
        proyecto_dir=proyecto,
        evidencias_dir=Path(os.getenv("QA_EVIDENCIAS", proyecto / "Evidencias")).resolve(),
        resultados_jsonl=Path(res) if res else None,
    )

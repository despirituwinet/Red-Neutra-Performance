@echo off
REM Runner local del analista (Windows). Conecta la VPN antes de ejecutar.
REM Uso: iniciar_runner.bat http://servidor-qa:8080 Percy
cd /d %~dp0
if not exist .venv (
  python -m venv .venv
  call .venv\Scripts\activate
  pip install -q -r requirements.txt
  playwright install chromium
) else (
  call .venv\Scripts\activate
)
python -m runner.runner_local --servidor %1 --analista %2
pause

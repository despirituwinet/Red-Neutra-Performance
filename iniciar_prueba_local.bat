@echo off
REM Prueba local en un solo PC (sin servidor): app web en http://127.0.0.1:8080 + runner.
REM Conecta la VPN antes de ejecutar casos. Uso: iniciar_prueba_local.bat Percy
cd /d %~dp0
if "%~1"=="" (
  echo Uso: iniciar_prueba_local.bat TuNombre   ^(Daniel, Priscila o Percy^)
  pause
  exit /b 1
)
if not exist .venv (
  echo Instalando dependencias por primera vez...
  python -m venv .venv
  call .venv\Scripts\activate
  pip install -r requirements.txt
  playwright install chromium
) else (
  call .venv\Scripts\activate
)
start "QA - app web (no cerrar)" cmd /k ".venv\Scripts\activate && uvicorn app.main:app --host 127.0.0.1 --port 8080"
timeout /t 5 /nobreak >nul
start "" http://127.0.0.1:8080
python -m runner.runner_local --servidor http://127.0.0.1:8080 --analista %1
pause

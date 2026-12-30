@echo off
REM Runner local del analista (Windows). Conecta la VPN antes de ejecutar.
REM Uso: iniciar_runner.bat http://servidor-qa:8080 Percy
cd /d "%~dp0"
where npm.cmd >nul 2>&1 || (
  echo Instala Node.js para ejecutar las pruebas con Playwright Test.
  exit /b 1
)
if not exist .venv (
  python -m venv .venv
  call .venv\Scripts\activate
  pip install -q -r requirements.txt
) else (
  call .venv\Scripts\activate
)
if not exist node_modules\@playwright\test\cli.js (
  call npm.cmd ci || exit /b 1
)
node node_modules\@playwright\test\cli.js install chromium || exit /b 1
python -m runner.runner_local --servidor %1 --analista %2
pause

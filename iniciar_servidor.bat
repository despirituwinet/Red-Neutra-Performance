@echo off
REM Inicia la app web en un servidor Windows. Requiere Python 3.11+.
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
pip install -q -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080

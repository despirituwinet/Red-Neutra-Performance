#!/usr/bin/env bash
# Inicia la app web en el servidor (Linux). Requiere Python 3.11+ y pandoc (opcional, mejora la conversión .docx).
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8080}"

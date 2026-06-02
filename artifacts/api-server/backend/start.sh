#!/bin/bash
set -e
BACKEND_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$BACKEND_DIR"
echo "[InsiderGuard] Installing Python dependencies..."
pip install -r requirements.txt -q
echo "[InsiderGuard] Starting FastAPI server on port ${PORT:-8080}..."
exec uvicorn main:app --host 0.0.0.0 --port "${PORT:-8080}" --reload

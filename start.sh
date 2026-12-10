#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
RUN_DIR="$ROOT/.run"
mkdir -p "$RUN_DIR"
BACKEND_PORT="${AGROMIND_BACKEND_PORT:-8001}"
FRONTEND_PORT="${AGROMIND_FRONTEND_PORT:-5174}"

if ! command -v python3 >/dev/null 2>&1; then echo "python3 is required" >&2; exit 1; fi
if ! command -v npm >/dev/null 2>&1; then echo "npm is required" >&2; exit 1; fi
if [[ ! -f .env ]]; then cp .env.example .env; echo "Created .env from .env.example (local SQLite defaults)."; fi
if [[ ! -x .venv/bin/python ]]; then python3 -m venv .venv; fi
if ! .venv/bin/python -c 'import fastapi, uvicorn, sqlalchemy, alembic, pydantic_settings, jose, passlib, multipart, numpy, pandas, sklearn, xgboost, lightgbm, joblib, cv2, torch, torchvision, PIL, qrcode, reportlab, shapely, httpx, email_validator' >/dev/null 2>&1; then
  .venv/bin/python -m pip install -r backend/requirements.txt
fi
if [[ ! -x frontend/node_modules/.bin/vite ]]; then (cd frontend && npm ci); fi
(cd backend && "$ROOT/.venv/bin/python" -m alembic upgrade head)

if [[ -f "$RUN_DIR/backend.pid" ]] && kill -0 "$(cat "$RUN_DIR/backend.pid")" 2>/dev/null && curl -fsS --max-time 2 "http://127.0.0.1:$BACKEND_PORT/api/health" >/dev/null 2>&1; then echo "Backend already running (PID $(cat "$RUN_DIR/backend.pid")) on $BACKEND_PORT."; else
  rm -f "$RUN_DIR/backend.pid"
  (cd backend; nohup "$ROOT/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port "$BACKEND_PORT" > "$RUN_DIR/backend.log" 2>&1 & echo $! > "$RUN_DIR/backend.pid")
fi
if [[ -f "$RUN_DIR/frontend.pid" ]] && kill -0 "$(cat "$RUN_DIR/frontend.pid")" 2>/dev/null && curl -fsS --max-time 2 "http://127.0.0.1:$FRONTEND_PORT/" >/dev/null 2>&1; then echo "Frontend already running (PID $(cat "$RUN_DIR/frontend.pid")) on $FRONTEND_PORT."; else
  rm -f "$RUN_DIR/frontend.pid"
  (cd frontend; VITE_API_TARGET="http://127.0.0.1:$BACKEND_PORT" VITE_PORT="$FRONTEND_PORT" nohup ./node_modules/.bin/vite --host 127.0.0.1 --port "$FRONTEND_PORT" --strictPort > "$RUN_DIR/frontend.log" 2>&1 & echo $! > "$RUN_DIR/frontend.pid")
fi
printf '%s\n' "$BACKEND_PORT" > "$RUN_DIR/backend.port"
printf '%s\n' "$FRONTEND_PORT" > "$RUN_DIR/frontend.port"
printf 'Starting AgroMind AI. Backend: http://127.0.0.1:%s/api/health | Frontend: http://127.0.0.1:%s\nLogs: %s\n' "$BACKEND_PORT" "$FRONTEND_PORT" "$RUN_DIR"

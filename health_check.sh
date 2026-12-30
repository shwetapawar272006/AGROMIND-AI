#!/usr/bin/env bash
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_DIR="$ROOT/.run"
BACKEND_PORT="${AGROMIND_BACKEND_PORT:-$(cat "$RUN_DIR/backend.port" 2>/dev/null || echo 8001)}"
FRONTEND_PORT="${AGROMIND_FRONTEND_PORT:-$(cat "$RUN_DIR/frontend.port" 2>/dev/null || echo 5174)}"
backend="$(curl -fsS --max-time 3 "http://127.0.0.1:$BACKEND_PORT/api/health" 2>/dev/null)" || { echo "Backend: UNAVAILABLE (start with ./start.sh)"; exit 1; }
printf 'Backend: %s\n' "$backend"
frontend_code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 3 "http://127.0.0.1:$FRONTEND_PORT/" 2>/dev/null)" || { echo "Frontend: UNAVAILABLE"; exit 1; }
if [[ "$frontend_code" == "200" ]]; then echo "Frontend: HTTP 200"; else echo "Frontend: HTTP $frontend_code"; exit 1; fi

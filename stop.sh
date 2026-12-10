#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_DIR="$ROOT/.run"
for service in frontend backend; do
  pidfile="$RUN_DIR/$service.pid"
  if [[ -f "$pidfile" ]]; then
    pid="$(cat "$pidfile")"
    if kill -0 "$pid" 2>/dev/null; then kill "$pid"; echo "Stopped $service (PID $pid)."; else echo "$service was not running."; fi
    rm -f "$pidfile"
  else echo "$service PID file not found."; fi
done
rm -f "$RUN_DIR/backend.port" "$RUN_DIR/frontend.port"

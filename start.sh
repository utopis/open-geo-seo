#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

# 1. Auto-copy .env.example to .env if missing
if [ ! -f ".env" ] && [ -f ".env.example" ]; then
  echo "==> Creating .env from .env.example"
  cp .env.example .env
fi

# 2. Resolve PORT (explicit PORT env var always overrides .env and default 8104)
if [ -z "${PORT:-}" ] && [ -f ".env" ]; then
  ENV_PORT="$(grep -E '^PORT=' .env | tail -n 1 | cut -d '=' -f 2- | tr -d '\"' | tr -d "'" | tr -d '[:space:]' || true)"
  if [ -n "$ENV_PORT" ]; then
    PORT="$ENV_PORT"
  fi
fi
PORT="${PORT:-8104}"
HOST="${HOST:-0.0.0.0}"

# Validate PORT is numeric
if ! [[ "$PORT" =~ ^[0-9]+$ ]] || [ "$PORT" -lt 1 ] || [ "$PORT" -gt 65535 ]; then
  echo "Error: Invalid PORT '${PORT}'. Must be an integer between 1 and 65535." >&2
  exit 1
fi

# 3. Fail fast with a clear message if the target port is already in use
port_is_busy() {
  local port="$1"
  if command -v ss >/dev/null 2>&1; then
    ss -ltnH 2>/dev/null | awk '{print $4}' | grep -qE "(:|\\])${port}$" && return 0 || return 1
  elif command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"${port}" -sTCP:LISTEN >/dev/null 2>&1 && return 0 || return 1
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c "import socket, sys; s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); rc = s.connect_ex(('127.0.0.1', ${port})); s.close(); sys.exit(0 if rc == 0 else 1)" && return 0 || return 1
  fi
  return 1
}

if port_is_busy "$PORT"; then
  echo "Error: Port ${PORT} is already in use." >&2
  echo "Stop the existing process on port ${PORT}, or launch on another port with:" >&2
  echo "  PORT=8105 ./start.sh" >&2
  exit 1
fi

# 4. Ensure Python virtualenv & dependencies via uv
if ! command -v uv >/dev/null 2>&1; then
  echo "Error: 'uv' is required. Install it from https://docs.astral.sh/uv/" >&2
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "==> Creating Python virtualenv (.venv)"
  uv venv --python 3.13 .venv || uv venv .venv
fi

if ! .venv/bin/python -c "import fastapi, duckdb, uvicorn" >/dev/null 2>&1; then
  echo "==> Installing Python dependencies"
  uv sync
fi

# 5. Build frontend if ./web/dist is missing
if [ ! -f "web/dist/index.html" ]; then
  echo "==> Building React frontend (./web/dist)"
  (cd web && npm install && npm run build)
fi

mkdir -p data

echo ""
echo "=========================================================="
echo "  Open GEO/SEO — AI Citation & Rank Tracker (AI Commerce)"
echo "  ==> Open http://localhost:${PORT}"
echo "=========================================================="
echo ""

exec .venv/bin/uvicorn app.main:app --host "${HOST}" --port "${PORT}"

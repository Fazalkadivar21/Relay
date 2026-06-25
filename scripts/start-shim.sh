#!/usr/bin/env bash
set -euo pipefail

HOST="${SHIM_HOST:-127.0.0.1}"
PORT="${SHIM_PORT:-8082}"

exec uvicorn cc_chatgpt_shim.app:app --host "$HOST" --port "$PORT"

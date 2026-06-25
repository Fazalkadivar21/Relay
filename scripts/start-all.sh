#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f ".venv/bin/activate" ]]; then
  echo "Missing .venv. Run: python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[test]'" >&2
  exit 1
fi
source ".venv/bin/activate"

ENV_FILE="${SHIM_ENV_FILE:-.env}"
if [[ ! -f "$ENV_FILE" ]]; then
  ENV_FILE="examples/.env.example"
fi

set -a
source "$ENV_FILE"
set +a

CONFIG_PATH="${LITELLM_CONFIG_PATH:-litellm-config.yaml}"
if [[ ! -f "$CONFIG_PATH" ]]; then
  CONFIG_PATH="examples/litellm-config.yaml"
fi

LITELLM_HOST="${LITELLM_HOST:-127.0.0.1}"
LITELLM_PORT="${LITELLM_PORT:-4000}"
SHIM_HOST="${SHIM_HOST:-127.0.0.1}"
SHIM_PORT="${SHIM_PORT:-8082}"

PYTHON_BIN="${PYTHON_BIN:-python}"
UVICORN_BIN="${UVICORN_BIN:-uvicorn}"
if [[ -x ".venv/bin/python" ]]; then
  PYTHON_BIN=".venv/bin/python"
fi
if [[ -x ".venv/bin/uvicorn" ]]; then
  UVICORN_BIN=".venv/bin/uvicorn"
fi

cleanup() {
  trap - INT TERM EXIT
  [[ -n "${SHIM_PID:-}" ]] && kill "$SHIM_PID" 2>/dev/null || true
  [[ -n "${LITELLM_PID:-}" ]] && kill "$LITELLM_PID" 2>/dev/null || true
  wait "$SHIM_PID" "$LITELLM_PID" 2>/dev/null || true
}
trap cleanup INT TERM EXIT

echo "Starting LiteLLM on http://${LITELLM_HOST}:${LITELLM_PORT} using ${CONFIG_PATH}"
"$PYTHON_BIN" -m cc_chatgpt_shim.litellm_asyncio --config "$CONFIG_PATH" --host "$LITELLM_HOST" --port "$LITELLM_PORT" &
LITELLM_PID=$!

echo "Starting shim on http://${SHIM_HOST}:${SHIM_PORT}"
"$UVICORN_BIN" cc_chatgpt_shim.app:app --host "$SHIM_HOST" --port "$SHIM_PORT" &
SHIM_PID=$!

cat <<EOF

Servers are starting.

Claude Code command for another terminal:
  export ANTHROPIC_BASE_URL=http://${SHIM_HOST}:${SHIM_PORT}
  export ANTHROPIC_AUTH_TOKEN=${ANTHROPIC_AUTH_TOKEN}
  claude

Or run:
  scripts/claude-code.sh

Press Ctrl+C here to stop LiteLLM and the shim.
EOF

wait -n "$LITELLM_PID" "$SHIM_PID"

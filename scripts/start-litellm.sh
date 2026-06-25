#!/usr/bin/env bash
set -euo pipefail

CONFIG_PATH="${LITELLM_CONFIG_PATH:-litellm-config.yaml}"
HOST="${LITELLM_HOST:-127.0.0.1}"
PORT="${LITELLM_PORT:-4000}"
PYTHON_BIN="${PYTHON_BIN:-python}"
if [[ -x ".venv/bin/python" ]]; then
  PYTHON_BIN=".venv/bin/python"
fi

exec "$PYTHON_BIN" -m cc_chatgpt_shim.litellm_asyncio --config "$CONFIG_PATH" --host "$HOST" --port "$PORT"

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

HOST="${SHIM_HOST:-127.0.0.1}"
PORT="${SHIM_PORT:-8082}"

export ANTHROPIC_BASE_URL="${ANTHROPIC_BASE_URL:-http://${HOST}:${PORT}}"
export ANTHROPIC_AUTH_TOKEN="${ANTHROPIC_AUTH_TOKEN:?Set ANTHROPIC_AUTH_TOKEN to the local shim token}"

exec claude "$@"

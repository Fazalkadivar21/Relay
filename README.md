# Claude Code ChatGPT Subscription Shim

Local FastAPI shim that exposes the small Anthropic Messages API surface Claude Code uses and forwards those requests to a local LiteLLM proxy backed by ChatGPT subscription/Codex OAuth models.

```text
Claude Code -> local Anthropic-compatible shim -> local LiteLLM proxy -> ChatGPT subscription provider
```

## What it implements

- `POST /v1/messages`
- `POST /v1/messages/count_tokens`
- `GET /v1/models`
- `GET /healthz`

The project is intentionally narrow. It is meant for local personal use, not as a full Anthropic API replacement or a production multi-user gateway.

## Requirements

- Python 3.11+
- A working `claude` CLI installation
- ChatGPT subscription access through LiteLLM's ChatGPT/Codex OAuth provider flow

## Install

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[test]"
```

## Configure

Copy the example files:

```bash
cp examples/.env.example .env
cp examples/litellm-config.yaml litellm-config.yaml
```

Default `.env` values:

```dotenv
ANTHROPIC_AUTH_TOKEN=local-dev-token-change-me
LITELLM_BASE_URL=http://127.0.0.1:4000
LITELLM_API_KEY=
SHIM_HOST=127.0.0.1
SHIM_PORT=8082
SHIM_LOG_PROMPTS=false
SHIM_MODEL_OPUS=chatgpt-opus
SHIM_MODEL_SONNET=chatgpt-sonnet
SHIM_MODEL_HAIKU=chatgpt-haiku
```

Important settings:

- `ANTHROPIC_AUTH_TOKEN` is the local bearer token Claude Code must send to the shim.
- `LITELLM_BASE_URL` points the shim at LiteLLM. The default is `http://127.0.0.1:4000`.
- `LITELLM_API_KEY` is optional and only needed if your local LiteLLM proxy requires auth.
- `SHIM_MODEL_OPUS`, `SHIM_MODEL_SONNET`, and `SHIM_MODEL_HAIKU` map Claude model families to LiteLLM model aliases.
- `SHIM_LOG_PROMPTS=true` enables request prompt logging.

Default LiteLLM aliases in `litellm-config.yaml`:

- `chatgpt-opus`
- `chatgpt-sonnet`
- `chatgpt-haiku`

The example config routes all three aliases to `chatgpt/gpt-5.5`.

## Model routing

Claude-facing model names are matched by family and rewritten to LiteLLM aliases:

- `claude-opus-4-20250514` or any model name containing `opus` -> `SHIM_MODEL_OPUS`
- `claude-sonnet-4-20250514` or any model name containing `sonnet` -> `SHIM_MODEL_SONNET`
- `claude-3-5-haiku-20241022` or any model name containing `haiku` -> `SHIM_MODEL_HAIKU`

If a model name does not match any family, the shim currently falls back to the Sonnet alias.

`GET /v1/models` currently returns:

- `claude-opus-4-20250514`
- `claude-sonnet-4-20250514`
- `claude-3-5-haiku-20241022`

## Run

Start LiteLLM and the shim together:

```bash
scripts/start-all.sh
```

That script:

- activates `.venv`
- loads `.env` if present, otherwise `examples/.env.example`
- uses `litellm-config.yaml` if present, otherwise `examples/litellm-config.yaml`
- starts LiteLLM on `127.0.0.1:4000` by default
- starts the shim on `127.0.0.1:8082` by default

Complete the interactive ChatGPT OAuth flow if LiteLLM prompts for it.

In another terminal, launch Claude Code through the shim:

```bash
scripts/claude-code.sh
```

That wrapper exports:

```bash
ANTHROPIC_BASE_URL=http://127.0.0.1:8082
ANTHROPIC_AUTH_TOKEN=...
```

and then runs `claude`.

## Run manually

Start LiteLLM:

```bash
scripts/start-litellm.sh
```

Start the shim:

```bash
scripts/start-shim.sh
```

Then point Claude Code at it:

```bash
export ANTHROPIC_BASE_URL=http://127.0.0.1:8082
export ANTHROPIC_AUTH_TOKEN=local-dev-token-change-me
claude
```

## Behavior notes

- The shim requires either `Authorization: Bearer <token>` or `x-api-key` matching `ANTHROPIC_AUTH_TOKEN`.
- Requests are forwarded to LiteLLM using an `x-request-id`, which is also returned in shim responses.
- `system` content is flattened into a prepended user message because the upstream config disables system-message support in the provided example.
- Streaming responses are translated into Anthropic-style SSE events.
- `count_tokens` falls back to a local estimate when the upstream token count endpoint fails.

## Test

```bash
. .venv/bin/activate
pytest
```

The tests cover auth, model listing, request normalization, SSE translation, upstream error mapping, and token count fallback behavior.

## Limitations

This project does not currently aim to provide:

- the full Anthropic API surface
- hosted Anthropic tools or Files API support
- strict prompt caching compatibility guarantees
- production-ready authentication or tenancy
- exact token counting when LiteLLM token count support is unavailable

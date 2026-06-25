from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any


def encode_sse(event: str, data: dict[str, Any]) -> bytes:
    payload = json.dumps(data, separators=(",", ":"))
    return f"event: {event}\ndata: {payload}\n\n".encode()


async def translate_upstream_sse(
    upstream_lines: AsyncIterator[str],
    *,
    requested_model: str,
) -> AsyncIterator[bytes]:
    saw_message_start = False
    saw_message_stop = False

    async for event, data in parse_sse(upstream_lines):
        if data == "[DONE]":
            continue
        if not isinstance(data, dict):
            continue

        event_name = event or data.get("type")
        if event_name == "message_start":
            saw_message_start = True
            message = data.get("message", {})
            if isinstance(message, dict):
                message["model"] = requested_model
            yield encode_sse("message_start", data)
            continue

        if event_name == "message_stop":
            saw_message_stop = True
            yield encode_sse("message_stop", data)
            continue

        if event_name:
            yield encode_sse(str(event_name), data)

    if not saw_message_start:
        yield encode_sse(
            "message_start",
            {
                "type": "message_start",
                "message": {
                    "id": "msg_shim_stream",
                    "type": "message",
                    "role": "assistant",
                    "model": requested_model,
                    "content": [],
                    "stop_reason": None,
                    "stop_sequence": None,
                    "usage": {"input_tokens": 0, "output_tokens": 0},
                },
            },
        )
    if not saw_message_stop:
        yield encode_sse("message_stop", {"type": "message_stop"})


async def parse_sse(lines: AsyncIterator[str]) -> AsyncIterator[tuple[str | None, Any]]:
    event: str | None = None
    data_lines: list[str] = []

    async for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        if not line:
            if data_lines:
                yield event, _decode_data("\n".join(data_lines))
            event = None
            data_lines = []
            continue
        if line.startswith(":"):
            continue
        if line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            data_lines.append(line[5:].strip())

    if data_lines:
        yield event, _decode_data("\n".join(data_lines))


def _decode_data(raw: str) -> Any:
    if raw == "[DONE]":
        return raw
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw

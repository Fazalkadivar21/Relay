from __future__ import annotations

import json

from cc_chatgpt_shim.sse import parse_sse, translate_upstream_sse


async def _lines(text: str):
    for line in text.splitlines():
        yield line


async def test_parse_sse_events():
    events = [
        item
        async for item in parse_sse(
            _lines('event: ping\ndata: {"type":"ping"}\n\nevent: done\ndata: [DONE]\n\n')
        )
    ]

    assert events == [("ping", {"type": "ping"}), ("done", "[DONE]")]


async def test_translate_sse_inserts_stop_when_missing():
    chunks = [
        chunk.decode()
        async for chunk in translate_upstream_sse(
            _lines(
                'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,'
                '"delta":{"type":"text_delta","text":"hi"}}\n\n'
            ),
            requested_model="claude-sonnet-4-20250514",
        )
    ]

    assert chunks[0].startswith("event: content_block_delta")
    assert chunks[1].startswith("event: message_start")
    assert chunks[2].startswith("event: message_stop")
    assert json.loads(chunks[1].split("data: ", 1)[1])["message"]["model"] == (
        "claude-sonnet-4-20250514"
    )

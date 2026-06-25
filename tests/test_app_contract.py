from __future__ import annotations

import json

import httpx

from cc_chatgpt_shim.app import count_tokens, messages
from helpers import anthropic_request


def response_json(response):
    return json.loads(response.body)


async def response_text(response):
    return b"".join([chunk async for chunk in response.body_iterator]).decode()


async def test_basic_non_streaming_request(fake_request, install_upstream, settings):
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "chatgpt-sonnet",
                "content": [{"type": "text", "text": "hello"}],
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 3, "output_tokens": 1},
            },
        )

    install_upstream(handler)

    response = await messages(
        fake_request(anthropic_request(system="Be useful.")),
        auth=None,
        settings=settings,
    )

    assert response.status_code == 200
    assert response_json(response)["model"] == "claude-sonnet-4-20250514"
    assert seen["path"] == "/v1/messages"
    assert seen["body"]["model"] == "chatgpt-sonnet"
    assert "system" not in seen["body"]


async def test_streaming_text_response(fake_request, install_upstream, settings):
    upstream_sse = (
        'event: message_start\ndata: {"type":"message_start","message":{"id":"msg_1",'
        '"type":"message","role":"assistant","model":"chatgpt-sonnet","content":[]}}\n\n'
        'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,'
        '"delta":{"type":"text_delta","text":"hi"}}\n\n'
        'event: message_stop\ndata: {"type":"message_stop"}\n\n'
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=upstream_sse.encode(),
            headers={"content-type": "text/event-stream"},
        )

    install_upstream(handler)

    response = await messages(
        fake_request(anthropic_request(stream=True)),
        auth=None,
        settings=settings,
    )
    text = await response_text(response)

    assert response.status_code == 200
    assert "event: message_start" in text
    assert "event: content_block_delta" in text
    assert text.index("event: message_start") < text.index("event: message_stop")
    assert '"model":"claude-sonnet-4-20250514"' in text


async def test_streaming_tool_call_response(fake_request, install_upstream, settings):
    upstream_sse = (
        'event: message_start\ndata: {"type":"message_start","message":{"id":"msg_1",'
        '"type":"message","role":"assistant","model":"chatgpt-sonnet","content":[]}}\n\n'
        'event: content_block_start\ndata: {"type":"content_block_start","index":0,'
        '"content_block":{"type":"tool_use","id":"toolu_1","name":"edit","input":{}}}\n\n'
        'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,'
        '"delta":{"type":"input_json_delta","partial_json":"{\\"path\\":"}}\n\n'
        'event: message_stop\ndata: {"type":"message_stop"}\n\n'
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=upstream_sse.encode())

    install_upstream(handler)

    response = await messages(
        fake_request(anthropic_request(stream=True)),
        auth=None,
        settings=settings,
    )
    text = await response_text(response)

    assert response.status_code == 200
    assert "content_block_start" in text
    assert "input_json_delta" in text


async def test_upstream_oauth_token_expired_failure(fake_request, install_upstream, settings):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "OAuth token expired"}})

    install_upstream(handler)

    response = await messages(
        fake_request(anthropic_request()),
        auth=None,
        settings=settings,
    )

    assert response.status_code == 401
    assert response_json(response)["error"]["type"] == "authentication_error"
    assert "expired" in response_json(response)["error"]["message"]


async def test_count_tokens_falls_back_to_estimate(fake_request, install_upstream, settings):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": {"message": "not available"}})

    install_upstream(handler)

    response = await count_tokens(
        fake_request(anthropic_request(messages=[{"role": "user", "content": "hello world"}])),
        auth=None,
        settings=settings,
    )

    assert response.status_code == 200
    assert response_json(response)["input_tokens"] > 0

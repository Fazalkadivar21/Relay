from __future__ import annotations

from cc_chatgpt_shim.models import route_model
from cc_chatgpt_shim.normalize import normalize_messages_request


def test_routes_claude_families(settings):
    assert route_model("claude-opus-4-20250514", settings).upstream == "chatgpt-opus"
    assert route_model("claude-sonnet-4-20250514", settings).upstream == "chatgpt-sonnet"
    assert route_model("claude-3-5-haiku-20241022", settings).upstream == "chatgpt-haiku"


def test_unknown_model_falls_back_to_sonnet(settings):
    route = route_model("claude-future-model", settings)

    assert route.fallback is True
    assert route.upstream == "chatgpt-sonnet"


def test_normalizes_system_text_tool_use_and_tool_result(settings):
    route = route_model("claude-sonnet-4-20250514", settings)
    normalized = normalize_messages_request(
        {
            "model": "claude-sonnet-4-20250514",
            "system": "Be terse.",
            "max_tokens": 128,
            "unsupported": "drop me",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Call the tool"},
                        {"type": "tool_result", "tool_use_id": "toolu_1", "content": "ok"},
                    ],
                },
                {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "toolu_1",
                            "name": "read_file",
                            "input": {"path": "x"},
                        }
                    ],
                },
            ],
        },
        route,
    )

    assert normalized["model"] == "chatgpt-sonnet"
    assert "system" not in normalized
    assert "unsupported" not in normalized
    assert normalized["messages"][0]["content"][0]["text"].startswith("System instructions:")
    assert normalized["messages"][0]["content"][2]["type"] == "tool_result"
    assert normalized["messages"][1]["content"][0]["type"] == "tool_use"

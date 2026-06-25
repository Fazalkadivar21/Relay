from __future__ import annotations

from copy import deepcopy
from typing import Any

from .models import ModelRoute


PASS_THROUGH_FIELDS = {
    "model",
    "messages",
    "max_tokens",
    "metadata",
    "stop_sequences",
    "stream",
    "temperature",
    "thinking",
    "tool_choice",
    "tools",
    "top_k",
    "top_p",
}


def normalize_messages_request(body: dict[str, Any], route: ModelRoute) -> dict[str, Any]:
    normalized = {k: deepcopy(v) for k, v in body.items() if k in PASS_THROUGH_FIELDS}
    normalized["model"] = route.upstream

    messages = [_normalize_message(message) for message in normalized.get("messages", [])]
    system_blocks = _normalize_system(body.get("system"))
    if system_blocks:
        messages = _prepend_system_as_user_message(system_blocks, messages)
    normalized["messages"] = messages

    return normalized


def _normalize_message(message: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(message)
    result["content"] = normalize_content(result.get("content", ""))
    return result


def normalize_content(content: Any) -> list[dict[str, Any]]:
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    if isinstance(content, list):
        return [_normalize_block(block) for block in content]
    if isinstance(content, dict):
        return [_normalize_block(content)]
    return [{"type": "text", "text": str(content)}]


def _normalize_block(block: Any) -> dict[str, Any]:
    if isinstance(block, str):
        return {"type": "text", "text": block}
    if not isinstance(block, dict):
        return {"type": "text", "text": str(block)}

    block_type = block.get("type")
    if block_type in {"text", "tool_use", "tool_result", "image", "document"}:
        return deepcopy(block)
    if "text" in block:
        return {"type": "text", "text": str(block["text"])}
    return {"type": "text", "text": str(block)}


def _normalize_system(system: Any) -> list[dict[str, Any]]:
    if system is None:
        return []
    return normalize_content(system)


def _prepend_system_as_user_message(
    system_blocks: list[dict[str, Any]],
    messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    system_text = "\n\n".join(
        block.get("text", "") for block in system_blocks if block.get("type") == "text"
    ).strip()
    if not system_text:
        return messages

    system_content = [{"type": "text", "text": f"System instructions:\n{system_text}"}]
    if messages and messages[0].get("role") == "user":
        first = deepcopy(messages[0])
        first["content"] = system_content + first.get("content", [])
        return [first, *messages[1:]]
    return [{"role": "user", "content": system_content}, *messages]

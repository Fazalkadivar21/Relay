from __future__ import annotations

from typing import Any


def estimate_input_tokens(body: dict[str, Any]) -> int:
    text = _body_text(body)
    # Conservative rough estimate for English/code prompts.
    return max(1, (len(text) + 3) // 4)


def _body_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, list):
        return "\n".join(_body_text(item) for item in value)
    if isinstance(value, dict):
        parts: list[str] = []
        for key in ("text", "content", "input", "name"):
            if key in value:
                parts.append(_body_text(value[key]))
        if not parts:
            parts.extend(_body_text(item) for item in value.values())
        return "\n".join(parts)
    return str(value)

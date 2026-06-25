from __future__ import annotations

from typing import Any


def anthropic_request(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 128,
        "messages": [{"role": "user", "content": "hello"}],
    }
    body.update(overrides)
    return body

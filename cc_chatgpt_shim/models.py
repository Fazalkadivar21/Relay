from __future__ import annotations

import re
from dataclasses import dataclass

from .settings import Settings


CLAUDE_MODEL_IDS = [
    "claude-opus-4-20250514",
    "claude-sonnet-4-20250514",
    "claude-3-5-haiku-20241022",
]


@dataclass(frozen=True)
class ModelRoute:
    requested: str
    upstream: str
    matched_family: str
    fallback: bool = False


def route_model(model: str, settings: Settings) -> ModelRoute:
    normalized = model.lower()
    routes: list[tuple[str, str, str]] = [
        ("opus", settings.model_opus, r"(^|[-_/])opus([-_/]|$)"),
        ("sonnet", settings.model_sonnet, r"(^|[-_/])sonnet([-_/]|$)"),
        ("haiku", settings.model_haiku, r"(^|[-_/])haiku([-_/]|$)"),
    ]
    for family, upstream, pattern in routes:
        if re.search(pattern, normalized):
            return ModelRoute(requested=model, upstream=upstream, matched_family=family)

    if settings.unknown_model_policy == "error":
        raise KeyError(model)
    return ModelRoute(
        requested=model,
        upstream=settings.model_sonnet,
        matched_family="sonnet",
        fallback=True,
    )


def list_models() -> dict[str, list[dict[str, str]]]:
    return {
        "data": [
            {
                "id": model_id,
                "type": "model",
                "display_name": model_id,
            }
            for model_id in CLAUDE_MODEL_IDS
        ]
    }

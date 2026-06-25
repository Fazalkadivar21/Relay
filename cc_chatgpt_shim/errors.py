from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse


def anthropic_error(
    status_code: int,
    error_type: str,
    message: str,
    *,
    request_id: str | None = None,
    extra: dict[str, Any] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": "error",
        "error": {
            "type": error_type,
            "message": message,
        },
    }
    if extra:
        body["error"].update(extra)

    headers = {"x-request-id": request_id} if request_id else None
    return JSONResponse(status_code=status_code, content=body, headers=headers)


def upstream_error_type(status_code: int, text: str) -> str:
    lower_text = text.lower()
    if status_code in {401, 403}:
        if "expired" in lower_text or "oauth" in lower_text or "token" in lower_text:
            return "authentication_error"
        return "permission_error"
    if status_code == 404:
        return "not_found_error"
    if status_code == 429:
        return "rate_limit_error"
    if status_code >= 500:
        return "api_error"
    return "invalid_request_error"

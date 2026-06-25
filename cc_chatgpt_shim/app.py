from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .errors import anthropic_error, upstream_error_type
from .models import list_models, route_model
from .normalize import normalize_messages_request
from .settings import Settings, get_settings
from .sse import translate_upstream_sse
from .tokens import estimate_input_tokens

logger = logging.getLogger("cc_chatgpt_shim")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    timeout = httpx.Timeout(
        settings.request_timeout_seconds,
        connect=settings.connect_timeout_seconds,
    )
    app.state.http = httpx.AsyncClient(base_url=settings.litellm_url, timeout=timeout)
    try:
        yield
    finally:
        await app.state.http.aclose()


class RequestLoggingMiddleware:
    def __init__(self, inner: ASGIApp) -> None:
        self.inner = inner

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.inner(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        request_id = headers.get(b"x-request-id", f"req_{uuid.uuid4().hex[:16]}".encode()).decode()
        scope.setdefault("state", {})["request_id"] = request_id
        start = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                mutable = MutableHeaders(scope=message)
                mutable["x-request-id"] = request_id
            await send(message)

        try:
            await self.inner(scope, receive, send_wrapper)
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000
            logger.info(
                "request_id=%s method=%s path=%s status=%s latency_ms=%.1f",
                request_id,
                scope.get("method"),
                scope.get("path"),
                status_code,
                elapsed_ms,
            )


app = FastAPI(title="Claude Code ChatGPT Shim", version="0.1.0", lifespan=lifespan)
app.add_middleware(RequestLoggingMiddleware)


async def require_auth(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None | JSONResponse:
    token = _extract_token(authorization) or x_api_key
    if not token or token != settings.anthropic_auth_token:
        return anthropic_error(401, "authentication_error", "Missing or invalid local bearer token")
    return None


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/models", response_model=None)
async def models(auth: None | JSONResponse = Depends(require_auth)) -> dict[str, Any] | JSONResponse:
    if auth is not None:
        return auth
    return list_models()


@app.post("/v1/messages", response_model=None)
async def messages(
    request: Request,
    auth: None | JSONResponse = Depends(require_auth),
    settings: Settings = Depends(get_settings),
) -> JSONResponse | StreamingResponse:
    if auth is not None:
        return auth

    request_id = request.state.request_id
    try:
        body = await request.json()
    except Exception:
        return anthropic_error(400, "invalid_request_error", "Request body must be valid JSON")

    if not isinstance(body, dict):
        return anthropic_error(400, "invalid_request_error", "Request body must be a JSON object")

    try:
        route = route_model(str(body.get("model", "")), settings)
    except KeyError:
        return anthropic_error(404, "not_found_error", f"Unknown model: {body.get('model')}")

    upstream_body = normalize_messages_request(body, route)
    _log_upstream_start(request_id, route.requested, route.upstream, bool(upstream_body.get("stream")))

    if upstream_body.get("stream"):
        return await _stream_messages(request, upstream_body, route.requested, request_id, settings)
    return await _non_stream_messages(request, upstream_body, route.requested, request_id, settings)


@app.post("/v1/messages/count_tokens", response_model=None)
async def count_tokens(
    request: Request,
    auth: None | JSONResponse = Depends(require_auth),
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    if auth is not None:
        return auth

    request_id = request.state.request_id
    try:
        body = await request.json()
    except Exception:
        return anthropic_error(400, "invalid_request_error", "Request body must be valid JSON")

    if not isinstance(body, dict):
        return anthropic_error(400, "invalid_request_error", "Request body must be a JSON object")

    try:
        route = route_model(str(body.get("model", "")), settings)
    except KeyError:
        return anthropic_error(404, "not_found_error", f"Unknown model: {body.get('model')}")

    upstream_body = normalize_messages_request(body, route)
    try:
        response = await _http(request).post(
            "/v1/messages/count_tokens",
            json=upstream_body,
            headers=_upstream_headers(settings, request_id),
        )
    except httpx.HTTPError as exc:
        logger.warning("request_id=%s token_count_upstream_failed=%r approximate=true", request_id, exc)
        return JSONResponse({"input_tokens": estimate_input_tokens(upstream_body)})

    if response.is_success:
        return JSONResponse(_coerce_token_count_response(response.json(), upstream_body))

    logger.warning(
        "request_id=%s token_count_status=%s approximate=true",
        request_id,
        response.status_code,
    )
    return JSONResponse({"input_tokens": estimate_input_tokens(upstream_body)})


async def _non_stream_messages(
    request: Request,
    upstream_body: dict[str, Any],
    requested_model: str,
    request_id: str,
    settings: Settings,
) -> JSONResponse:
    try:
        response = await _http(request).post(
            "/v1/messages",
            json=upstream_body,
            headers=_upstream_headers(settings, request_id),
        )
    except httpx.HTTPError as exc:
        logger.exception("request_id=%s upstream_http_error=%r", request_id, exc)
        return anthropic_error(502, "api_error", "LiteLLM upstream request failed", request_id=request_id)

    logger.info("request_id=%s upstream_status=%s", request_id, response.status_code)
    if not response.is_success:
        return _map_upstream_error(response, request_id)

    payload = response.json()
    if isinstance(payload, dict):
        payload["model"] = requested_model
    return JSONResponse(payload)


async def _stream_messages(
    request: Request,
    upstream_body: dict[str, Any],
    requested_model: str,
    request_id: str,
    settings: Settings,
) -> StreamingResponse | JSONResponse:
    client = _http(request)
    stream_context = client.stream(
        "POST",
        "/v1/messages",
        json=upstream_body,
        headers=_upstream_headers(settings, request_id),
    )

    try:
        response = await stream_context.__aenter__()
    except httpx.HTTPError as exc:
        logger.exception("request_id=%s upstream_stream_error=%r", request_id, exc)
        return anthropic_error(502, "api_error", "LiteLLM upstream stream failed", request_id=request_id)

    if not response.is_success:
        content = await response.aread()
        await stream_context.__aexit__(None, None, None)
        fake = httpx.Response(
            response.status_code,
            content=content,
            headers=response.headers,
            request=response.request,
        )
        return _map_upstream_error(fake, request_id)

    async def body() -> AsyncIterator[bytes]:
        try:
            async for chunk in translate_upstream_sse(response.aiter_lines(), requested_model=requested_model):
                yield chunk
        finally:
            await stream_context.__aexit__(None, None, None)

    return StreamingResponse(
        body(),
        media_type="text/event-stream",
        headers={
            "cache-control": "no-cache",
            "x-request-id": request_id,
        },
    )


def _extract_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() == "bearer" and token:
        return token
    return None


def _upstream_headers(settings: Settings, request_id: str) -> dict[str, str]:
    headers = {"x-request-id": request_id}
    if settings.litellm_api_key:
        headers["authorization"] = f"Bearer {settings.litellm_api_key}"
    return headers


def _map_upstream_error(response: httpx.Response, request_id: str) -> JSONResponse:
    try:
        detail = response.json()
        message = _extract_error_message(detail)
    except Exception:
        message = response.text[:500] or "LiteLLM upstream returned an error"

    error_type = upstream_error_type(response.status_code, message)
    return anthropic_error(
        response.status_code,
        error_type,
        message,
        request_id=request_id,
    )


def _extract_error_message(detail: Any) -> str:
    if isinstance(detail, dict):
        error = detail.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
        if detail.get("message"):
            return str(detail["message"])
        if detail.get("detail"):
            return str(detail["detail"])
    return str(detail)


def _coerce_token_count_response(payload: Any, body: dict[str, Any]) -> dict[str, int]:
    if isinstance(payload, dict):
        if "input_tokens" in payload:
            return {"input_tokens": int(payload["input_tokens"])}
        if "total_tokens" in payload:
            return {"input_tokens": int(payload["total_tokens"])}
    return {"input_tokens": estimate_input_tokens(body)}


def _http(request: Request) -> httpx.AsyncClient:
    return request.app.state.http


def _log_upstream_start(request_id: str, requested_model: str, upstream_model: str, stream: bool) -> None:
    logger.info(
        "request_id=%s mapped_model=%s upstream_model=%s stream=%s",
        request_id,
        requested_model,
        upstream_model,
        stream,
    )

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from cc_chatgpt_shim.app import app
from cc_chatgpt_shim.settings import Settings, get_settings


@pytest.fixture
def settings() -> Settings:
    return Settings(
        anthropic_auth_token="test-token",
        litellm_base_url="http://litellm.test",
        model_opus="chatgpt-opus",
        model_sonnet="chatgpt-sonnet",
        model_haiku="chatgpt-haiku",
    )


class FakeRequest:
    def __init__(self, body: Any, request_id: str = "req_test") -> None:
        self._body = body
        self.state = SimpleNamespace(request_id=request_id)
        self.app = app

    async def json(self) -> Any:
        if isinstance(self._body, BaseException):
            raise self._body
        return self._body


@pytest.fixture(autouse=True)
async def test_app_state(settings: Settings):
    def override_settings() -> Settings:
        return settings

    app.dependency_overrides[get_settings] = override_settings

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": {"message": "unhandled mock route"}})

    app.state.http = httpx.AsyncClient(
        base_url=settings.litellm_url,
        transport=httpx.MockTransport(handler),
    )

    yield

    await app.state.http.aclose()
    app.dependency_overrides.clear()


@pytest.fixture
def install_upstream(settings: Settings) -> Callable[[Callable[[httpx.Request], httpx.Response]], None]:
    def install(handler: Callable[[httpx.Request], httpx.Response]) -> None:
        app.state.http = httpx.AsyncClient(
            base_url=settings.litellm_url,
            transport=httpx.MockTransport(handler),
        )

    return install


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"authorization": "Bearer test-token"}


@pytest.fixture
def fake_request() -> Callable[[Any], FakeRequest]:
    return FakeRequest

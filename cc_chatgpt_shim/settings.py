from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    anthropic_auth_token: str = Field(default="local-dev-token-change-me")
    litellm_base_url: HttpUrl = Field(default="http://127.0.0.1:4000")
    litellm_api_key: str | None = Field(default=None)
    request_timeout_seconds: float = Field(default=300.0)
    connect_timeout_seconds: float = Field(default=10.0)
    log_prompts: bool = Field(default=False, alias="SHIM_LOG_PROMPTS")

    model_opus: str = Field(default="chatgpt-opus", alias="SHIM_MODEL_OPUS")
    model_sonnet: str = Field(default="chatgpt-sonnet", alias="SHIM_MODEL_SONNET")
    model_haiku: str = Field(default="chatgpt-haiku", alias="SHIM_MODEL_HAIKU")

    unknown_model_policy: Literal["sonnet", "error"] = Field(default="sonnet")

    @property
    def litellm_url(self) -> str:
        return str(self.litellm_base_url).rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()

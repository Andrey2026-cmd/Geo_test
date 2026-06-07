"""Shared settings for independently deployed ADK agent services."""
from __future__ import annotations

from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AgentServiceSettings(BaseSettings):
    """Minimal runtime settings required by standalone bounded agent services."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="allow")

    environment: str = Field("prod", validation_alias=AliasChoices("ENVIRONMENT", "APP_ENV", "ENV"))
    log_level: str = Field("INFO", validation_alias=AliasChoices("LOG_LEVEL"))
    llm_provider: str = Field("gemini_structured", validation_alias=AliasChoices("LLM_PROVIDER"))
    llm_gateway_mode: str = Field("stub", validation_alias=AliasChoices("LLM_GATEWAY_MODE", "LLM_MODE"))
    llm_model: str = Field("gemini-2.5-flash", validation_alias=AliasChoices("LLM_MODEL", "VERTEX_MODEL"))
    vertex_project: str | None = Field(default=None, validation_alias=AliasChoices("VERTEX_PROJECT"))
    vertex_location: str | None = Field(default="us-central1", validation_alias=AliasChoices("VERTEX_LOCATION"))
    vertex_text_model: str = Field(
        default="gemini-2.5-flash",
        validation_alias=AliasChoices("VERTEX_TEXT_MODEL", "LLM_MODEL", "VERTEX_MODEL"),
    )
    vertex_vision_model: str = Field(
        default="gemini-2.5-flash",
        validation_alias=AliasChoices("VERTEX_VISION_MODEL"),
    )
    gemini_retry_backoff_seconds: float = Field(
        default=2.0,
        validation_alias=AliasChoices("GEMINI_RETRY_BACKOFF_SECONDS"),
    )
    agent_service_expected_audience: str = Field(
        default="https://localhost.invalid",
        validation_alias=AliasChoices("AGENT_SERVICE_EXPECTED_AUDIENCE"),
    )
    agent_allowed_caller_service_accounts: str = Field(
        default="backend@example.local",
        validation_alias=AliasChoices("AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS"),
    )

    def allowed_service_accounts(self) -> list[str]:
        """Return normalized caller service account emails."""
        return [item.strip() for item in str(self.agent_allowed_caller_service_accounts or "").split(",") if item.strip()]


@lru_cache()
def load_agent_service_settings() -> AgentServiceSettings:
    """Load service settings once per process."""
    return AgentServiceSettings()

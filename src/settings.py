"""Centralized, validated application settings (single env source)."""
from __future__ import annotations

import logging
import os
from functools import lru_cache
from typing import Optional

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .utils.log_redaction import RedactingLogFilter, install_redaction_logging_policy
from .utils.structured_logging import configure_structured_logging

logger = logging.getLogger(__name__)


def _should_skip_dotenv() -> bool:
    """Skip .env loading for pytest/test environment isolation."""
    environment = (os.getenv("ENVIRONMENT") or os.getenv("APP_ENV") or os.getenv("ENV") or "").strip().lower()
    return environment == "test" or "PYTEST_CURRENT_TEST" in os.environ


def _is_dev_mode(settings: "Settings") -> bool:
    """Return True when debug-level dependency logs are acceptable."""
    env = (settings.environment or "").strip().lower()
    if env in {"dev", "local", "development"}:
        return True

    debug_flag = (os.getenv("DEBUG") or "").strip().lower()
    return debug_flag in {"1", "true", "yes", "on"}


def _is_production_like_environment(environment: str) -> bool:
    normalized = (environment or "").strip().lower()
    return normalized in {"prod", "production", "staging", "stage", "preprod", "preproduction"}


def _configure_dependency_log_levels(settings: "Settings") -> None:
    """Prevent sensitive data leakage from verbose third-party loggers."""
    if _is_dev_mode(settings):
        dependency_level_name = settings.log_level.upper()
    else:
        dependency_level_name = "WARNING"

    dependency_level = getattr(logging, dependency_level_name, logging.WARNING)
    logging.getLogger("httpx").setLevel(dependency_level)
    logging.getLogger("httpcore").setLevel(dependency_level)


def _ensure_redaction_logging_enforced() -> None:
    """
    Ensure redaction policy is applied to the root pipeline and to any handlers
    that may have been attached after the first settings load.
    """
    install_redaction_logging_policy()

    root_logger = logging.getLogger()
    if not any(isinstance(flt, RedactingLogFilter) for flt in root_logger.filters):
        root_logger.addFilter(RedactingLogFilter())

    for handler in root_logger.handlers:
        if not any(isinstance(flt, RedactingLogFilter) for flt in handler.filters):
            handler.addFilter(RedactingLogFilter())


class Settings(BaseSettings):
    """Strongly typed application configuration + compatibility aliases."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="allow")

    # App runtime
    app_host: str = "0.0.0.0"
    app_port: int = 8080
    environment: str = Field("prod", validation_alias=AliasChoices("ENVIRONMENT", "APP_ENV", "ENV"))
    log_level: str = "INFO"
    bot_key: str = "geoproperty_scout_qld"

    # Integration providers
    messaging_provider: str = Field("telegram", validation_alias=AliasChoices("MESSAGING_PROVIDER"))

    # Telegram
    telegram_bot_token: str
    telegram_api_base: str = "https://api.telegram.org"
    telegram_webhook_secret: Optional[str] = None

    # Pub/Sub + GCP
    gcp_project_id: str = Field(..., validation_alias=AliasChoices("GCP_PROJECT_ID", "GOOGLE_CLOUD_PROJECT"))
    maps_api_key: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("MAPS_API_KEY"),
    )
    pubsub_topic_name: str = Field(..., validation_alias=AliasChoices("PUBSUB_TOPIC_NAME", "PUBSUB_TOPIC_ID"))
    pubsub_topic_id: Optional[str] = None
    pubsub_push_service_account_email: Optional[str] = None
    pubsub_push_audience: Optional[str] = None

    admin_chat_ids: list[int] = Field(default_factory=list)
    public_status_endpoints_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("PUBLIC_STATUS_ENDPOINTS_ENABLED"),
    )
    status_endpoint_token: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("STATUS_ENDPOINT_TOKEN"),
    )

    # LLM
    llm_provider: str = Field("gemini_structured", validation_alias=AliasChoices("LLM_PROVIDER"))
    llm_gateway_mode: str = Field("stub", validation_alias=AliasChoices("LLM_GATEWAY_MODE", "LLM_MODE"))
    llm_model: str = Field("gemini-2.0-flash", validation_alias=AliasChoices("LLM_MODEL", "VERTEX_MODEL"))

    # Vertex runtime
    vertex_project: Optional[str] = Field(default=None, validation_alias=AliasChoices("VERTEX_PROJECT"))
    vertex_location: Optional[str] = Field(default="us-central1", validation_alias=AliasChoices("VERTEX_LOCATION"))

    # Runtime rate limiting
    enable_distributed_rate_limit: bool = True
    rate_limit_backend: str = "firestore"
    rate_limit_max_events: int = 10
    rate_limit_window_seconds: int = 60
    rate_limit_fail_mode: str = "closed"
    allow_unsafe_rate_limit_fail_open_in_production: bool = False
    rate_limit_collection: str = "runtime_rate_limits"
    ingress_rate_limit_max_events: int = 20
    ingress_rate_limit_window_seconds: int = 60
    ingress_rate_limit_collection: str = "ingress_rate_limits"
    ingress_global_safety_cap_max_events: int = 2000

    # Processing lease / reclaim safety
    processing_lease_duration_seconds: int = 300
    processing_lease_renew_interval_seconds: int = 60
    processing_stale_reclaim_seconds: int = 300

    # GeoProperty integrations
    google_sheets_spreadsheet_id: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_SHEETS_SPREADSHEET_ID"),
    )
    google_drive_output_folder_id: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_DRIVE_OUTPUT_FOLDER_ID"),
    )
    qld_arcgis_base_url: str = Field(
        default="https://spatial-gis.information.qld.gov.au/arcgis/rest/services",
        validation_alias=AliasChoices("QLD_ARCGIS_BASE_URL"),
    )
    qld_region_layer_id: Optional[str] = Field(default=None, validation_alias=AliasChoices("QLD_REGION_LAYER_ID"))
    qld_parcel_layer_id: Optional[str] = Field(default=None, validation_alias=AliasChoices("QLD_PARCEL_LAYER_ID"))
    qld_imagery_export_url: Optional[str] = Field(default=None, validation_alias=AliasChoices("QLD_IMAGERY_EXPORT_URL"))
    vertex_text_model: str = Field(
        default="gemini-2.5-flash",
        validation_alias=AliasChoices("VERTEX_TEXT_MODEL", "LLM_MODEL", "VERTEX_MODEL"),
    )
    vertex_vision_model: str = Field(
        default="gemini-2.5-flash",
        validation_alias=AliasChoices("VERTEX_VISION_MODEL"),
    )

    @field_validator("gcp_project_id")
    @classmethod
    def _project_required(cls, value: str) -> str:
        if not value:
            raise ValueError("GCP project id must be provided")
        return value

    @field_validator("admin_chat_ids", mode="before")
    @classmethod
    def _parse_admin_ids(cls, value):
        if value in (None, "", []):
            return []
        if isinstance(value, (list, tuple)):
            return [int(item) for item in value]
        if isinstance(value, str):
            parts = [part.strip() for part in value.split(",") if part.strip()]
            return [int(part) for part in parts]
        return [int(value)]

    @field_validator("pubsub_topic_id")
    @classmethod
    def _default_topic_id(cls, value, info):
        if value:
            return value
        return info.data.get("pubsub_topic_name")

    @field_validator("messaging_provider")
    @classmethod
    def _normalize_messaging_provider(cls, value: str) -> str:
        normalized = (value or "none").strip().lower()
        if normalized not in {"telegram", "none"}:
            raise ValueError("MESSAGING_PROVIDER must be one of: telegram, none")
        return normalized

    @field_validator("rate_limit_backend")
    @classmethod
    def _normalize_rate_limit_backend(cls, value: str) -> str:
        normalized = (value or "firestore").strip().lower()
        if normalized not in {"firestore", "inmemory"}:
            raise ValueError("RATE_LIMIT_BACKEND must be one of: firestore, inmemory")
        return normalized

    @field_validator("rate_limit_fail_mode")
    @classmethod
    def _normalize_rate_limit_fail_mode(cls, value: str) -> str:
        normalized = (value or "closed").strip().lower()
        if normalized not in {"open", "closed"}:
            raise ValueError("RATE_LIMIT_FAIL_MODE must be one of: open, closed")
        return normalized

    @field_validator("llm_provider")
    @classmethod
    def _normalize_provider(cls, value: str) -> str:
        normalized = (value or "").strip().lower()
        if normalized not in {"fake", "vertex", "gemini_structured"}:
            raise ValueError("LLM_PROVIDER must be one of: fake, vertex, gemini_structured")
        return normalized

    @field_validator("llm_gateway_mode")
    @classmethod
    def _normalize_mode(cls, value: str) -> str:
        return (value or "stub").strip().lower()

    @field_validator(
        "processing_lease_duration_seconds",
        "processing_lease_renew_interval_seconds",
        "processing_stale_reclaim_seconds",
    )
    @classmethod
    def _validate_positive_processing_timers(cls, value: int) -> int:
        if int(value) <= 0:
            raise ValueError("Processing lease intervals must be positive integers")
        return int(value)

    @field_validator(
        "rate_limit_max_events",
        "rate_limit_window_seconds",
        "ingress_rate_limit_max_events",
        "ingress_rate_limit_window_seconds",
        "ingress_global_safety_cap_max_events",
    )
    @classmethod
    def _validate_positive_rate_limits(cls, value: int) -> int:
        if int(value) <= 0:
            raise ValueError("Rate limit values must be positive integers")
        return int(value)


def validate_settings(settings: Settings) -> None:
    """Fail-fast checks for conditional mandatory settings."""
    missing: list[str] = []

    if settings.llm_provider in {"vertex", "gemini_structured"}:
        if not settings.vertex_project:
            missing.append("VERTEX_PROJECT (required when LLM_PROVIDER is vertex or gemini_structured)")

    if settings.processing_lease_renew_interval_seconds >= settings.processing_lease_duration_seconds:
        missing.append("PROCESSING_LEASE_RENEW_INTERVAL_SECONDS must be lower than PROCESSING_LEASE_DURATION_SECONDS")
    if settings.processing_stale_reclaim_seconds < settings.processing_lease_duration_seconds:
        missing.append("PROCESSING_STALE_RECLAIM_SECONDS must be >= PROCESSING_LEASE_DURATION_SECONDS")

    if (
        _is_production_like_environment(settings.environment)
        and settings.rate_limit_fail_mode == "open"
        and not settings.allow_unsafe_rate_limit_fail_open_in_production
    ):
        missing.append(
            "RATE_LIMIT_FAIL_MODE=open is not allowed in production-like environments. "
            "Set RATE_LIMIT_FAIL_MODE=closed or explicitly set "
            "ALLOW_UNSAFE_RATE_LIMIT_FAIL_OPEN_IN_PRODUCTION=true to bypass this startup guard."
        )

    if missing:
        formatted = "; ".join(missing)
        raise ValueError(f"Invalid settings: missing required environment variables: {formatted}")


@lru_cache()
def _load_settings_cached() -> Settings:
    """Load and validate settings once; safe to cache because this is pure config loading."""
    settings = Settings(_env_file=None) if _should_skip_dotenv() else Settings()
    validate_settings(settings)
    return settings


def load_settings() -> Settings:
    """
    Load settings and apply runtime logging side effects.

    Settings stay cached, while logging/bootstrap side effects are re-applied
    on every call so newly attached handlers also receive redaction filters.
    """
    settings = _load_settings_cached()
    configure_structured_logging(level=getattr(logging, settings.log_level.upper(), logging.INFO))
    _ensure_redaction_logging_enforced()
    _configure_dependency_log_levels(settings)
    return settings


load_settings.cache_clear = _load_settings_cached.cache_clear  # type: ignore[attr-defined]
load_settings.cache_info = _load_settings_cached.cache_info  # type: ignore[attr-defined]

"""Centralized, validated application settings (single env source)."""
from __future__ import annotations

import logging
import os
from functools import lru_cache
from typing import Optional

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .settings_runtime import (
    configure_dependency_log_levels,
    ensure_redaction_logging_enforced,
    should_skip_dotenv,
)
from .settings_contract_support import (
    default_pubsub_topic_id,
    normalize_env_backed_string,
    normalize_llm_gateway_mode,
    normalize_llm_provider,
    normalize_messaging_provider,
    normalize_rate_limit_backend,
    normalize_rate_limit_fail_mode,
    normalize_result_export_language,
    parse_admin_chat_ids,
    validate_positive_processing_timer,
    validate_positive_rate_limit,
    validate_runtime_settings,
)
from .utils.structured_logging import configure_structured_logging

logger = logging.getLogger(__name__)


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
    geo_intake_agent_service_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GEO_INTAKE_AGENT_SERVICE_URL"),
    )
    geo_spatial_planning_agent_service_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GEO_SPATIAL_PLANNING_AGENT_SERVICE_URL"),
    )
    geo_vision_analysis_agent_service_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GEO_VISION_ANALYSIS_AGENT_SERVICE_URL"),
    )
    geo_intake_agent_audience: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GEO_INTAKE_AGENT_AUDIENCE"),
    )
    geo_spatial_planning_agent_audience: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GEO_SPATIAL_PLANNING_AGENT_AUDIENCE"),
    )
    geo_vision_analysis_agent_audience: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GEO_VISION_ANALYSIS_AGENT_AUDIENCE"),
    )
    geo_vision_callback_audience: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GEO_VISION_CALLBACK_AUDIENCE"),
    )
    geo_vision_agent_caller_service_accounts: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GEO_VISION_AGENT_CALLER_SERVICE_ACCOUNTS"),
    )
    geo_agent_request_timeout_seconds: int = Field(
        default=60,
        validation_alias=AliasChoices("GEO_AGENT_REQUEST_TIMEOUT_SECONDS"),
    )
    geo_agent_max_retries: int = Field(
        default=1,
        validation_alias=AliasChoices("GEO_AGENT_MAX_RETRIES"),
    )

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
    google_drive_folder_id: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_DRIVE_FOLDER_ID", "GOOGLE_DRIVE_OUTPUT_FOLDER_ID"),
    )
    google_drive_output_folder_id: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_DRIVE_OUTPUT_FOLDER_ID"),
    )
    google_drive_chunk_map_folder_id: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID"),
    )
    google_oauth_client_id: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_OAUTH_CLIENT_ID"),
    )
    google_oauth_client_secret: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_OAUTH_CLIENT_SECRET"),
    )
    google_oauth_refresh_token: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_OAUTH_REFRESH_TOKEN"),
    )
    result_export_language: str = Field(
        default="ru",
        validation_alias=AliasChoices("RESULT_EXPORT_LANGUAGE"),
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
    vision_prompt_cache_ttl_seconds: int = Field(
        default=300,
        validation_alias=AliasChoices("VISION_PROMPT_CACHE_TTL_SECONDS"),
    )
    vision_analysis_min_interval_seconds: float = Field(
        default=1.0,
        validation_alias=AliasChoices("VISION_ANALYSIS_MIN_INTERVAL_SECONDS"),
    )
    vision_analysis_timeout_seconds: int = Field(
        default=60,
        validation_alias=AliasChoices("VISION_ANALYSIS_TIMEOUT_SECONDS"),
    )
    gemini_retry_backoff_seconds: float = Field(
        default=2.0,
        validation_alias=AliasChoices("GEMINI_RETRY_BACKOFF_SECONDS"),
    )

    @field_validator("gcp_project_id")
    @classmethod
    def _project_required(cls, value: str) -> str:
        if not value:
            raise ValueError("GCP project id must be provided")
        return value

    @field_validator(
        "telegram_bot_token",
        "telegram_api_base",
        "telegram_webhook_secret",
        "pubsub_topic_name",
        "pubsub_topic_id",
        "pubsub_push_service_account_email",
        "pubsub_push_audience",
        "geo_intake_agent_service_url",
        "geo_spatial_planning_agent_service_url",
        "geo_vision_analysis_agent_service_url",
        "geo_intake_agent_audience",
        "geo_spatial_planning_agent_audience",
        "geo_vision_analysis_agent_audience",
        "geo_vision_callback_audience",
        "geo_vision_agent_caller_service_accounts",
        "status_endpoint_token",
        "llm_model",
        "vertex_project",
        "vertex_location",
        "google_drive_folder_id",
        "google_sheets_spreadsheet_id",
        "google_drive_output_folder_id",
        "google_drive_chunk_map_folder_id",
        "google_oauth_client_id",
        "google_oauth_client_secret",
        "google_oauth_refresh_token",
        "result_export_language",
        "qld_arcgis_base_url",
        "qld_region_layer_id",
        "qld_parcel_layer_id",
        "qld_imagery_export_url",
        "vertex_text_model",
        "vertex_vision_model",
        mode="before",
    )
    @classmethod
    def _normalize_env_backed_strings(cls, value):
        return normalize_env_backed_string(value)

    @field_validator("admin_chat_ids", mode="before")
    @classmethod
    def _parse_admin_ids(cls, value):
        return parse_admin_chat_ids(value)

    @field_validator("pubsub_topic_id")
    @classmethod
    def _default_topic_id(cls, value, info):
        return default_pubsub_topic_id(value, info.data.get("pubsub_topic_name"))

    @field_validator("messaging_provider")
    @classmethod
    def _normalize_messaging_provider(cls, value: str) -> str:
        return normalize_messaging_provider(value)

    @field_validator("rate_limit_backend")
    @classmethod
    def _normalize_rate_limit_backend(cls, value: str) -> str:
        return normalize_rate_limit_backend(value)

    @field_validator("rate_limit_fail_mode")
    @classmethod
    def _normalize_rate_limit_fail_mode(cls, value: str) -> str:
        return normalize_rate_limit_fail_mode(value)

    @field_validator("llm_provider")
    @classmethod
    def _normalize_provider(cls, value: str) -> str:
        return normalize_llm_provider(value)

    @field_validator("llm_gateway_mode")
    @classmethod
    def _normalize_mode(cls, value: str) -> str:
        return normalize_llm_gateway_mode(value)

    @field_validator("result_export_language")
    @classmethod
    def _normalize_result_export_language(cls, value: str) -> str:
        return normalize_result_export_language(value)

    @field_validator(
        "processing_lease_duration_seconds",
        "processing_lease_renew_interval_seconds",
        "processing_stale_reclaim_seconds",
    )
    @classmethod
    def _validate_positive_processing_timers(cls, value: int) -> int:
        return validate_positive_processing_timer(value)

    @field_validator(
        "rate_limit_max_events",
        "rate_limit_window_seconds",
        "ingress_rate_limit_max_events",
        "ingress_rate_limit_window_seconds",
        "ingress_global_safety_cap_max_events",
        "vision_prompt_cache_ttl_seconds",
        "vision_analysis_timeout_seconds",
        "geo_agent_request_timeout_seconds",
        "geo_agent_max_retries",
    )
    @classmethod
    def _validate_positive_rate_limits(cls, value: int) -> int:
        return validate_positive_rate_limit(value)


def validate_settings(settings: Settings) -> None:
    """Fail-fast checks for conditional mandatory settings."""
    validate_runtime_settings(settings)


@lru_cache()
def _load_settings_cached() -> Settings:
    """Load and validate settings once; safe to cache because this is pure config loading."""
    settings = Settings(_env_file=None) if should_skip_dotenv() else Settings()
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
    ensure_redaction_logging_enforced()
    configure_dependency_log_levels(
        environment=settings.environment,
        debug_flag=os.getenv("DEBUG") or "",
        log_level=settings.log_level,
    )
    return settings


load_settings.cache_clear = _load_settings_cached.cache_clear  # type: ignore[attr-defined]
load_settings.cache_info = _load_settings_cached.cache_info  # type: ignore[attr-defined]

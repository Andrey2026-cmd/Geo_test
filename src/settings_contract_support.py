"""Validation and normalization helpers for application settings contracts."""
from __future__ import annotations

from src.settings_runtime import is_production_like_environment, normalize_env_string


def normalize_env_backed_string(value: object) -> object:
    """Normalize env-provided string values before Pydantic stores them."""
    return normalize_env_string(value)


def parse_admin_chat_ids(value: object) -> list[int]:
    """Parse one admin chat-id field into a normalized integer list."""
    if value in (None, "", []):
        return []
    if isinstance(value, (list, tuple)):
        return [int(item) for item in value]
    if isinstance(value, str):
        parts = [part.strip() for part in value.split(",") if part.strip()]
        return [int(part) for part in parts]
    return [int(value)]


def default_pubsub_topic_id(value: str | None, topic_name: str | None) -> str | None:
    """Default the optional topic id to the configured topic name."""
    if value:
        return value
    return topic_name


def normalize_messaging_provider(value: str) -> str:
    """Normalize and validate the active messaging provider name."""
    normalized = (value or "none").strip().lower()
    if normalized not in {"telegram", "none"}:
        raise ValueError("MESSAGING_PROVIDER must be one of: telegram, none")
    return normalized


def normalize_rate_limit_backend(value: str) -> str:
    """Normalize and validate the configured rate limit backend."""
    normalized = (value or "firestore").strip().lower()
    if normalized not in {"firestore", "inmemory"}:
        raise ValueError("RATE_LIMIT_BACKEND must be one of: firestore, inmemory")
    return normalized


def normalize_rate_limit_fail_mode(value: str) -> str:
    """Normalize and validate the rate limit fail-mode policy."""
    normalized = (value or "closed").strip().lower()
    if normalized not in {"open", "closed"}:
        raise ValueError("RATE_LIMIT_FAIL_MODE must be one of: open, closed")
    return normalized


def normalize_llm_provider(value: str) -> str:
    """Normalize and validate the configured LLM provider."""
    normalized = (value or "").strip().lower()
    if normalized not in {"fake", "vertex", "gemini_structured"}:
        raise ValueError("LLM_PROVIDER must be one of: fake, vertex, gemini_structured")
    return normalized


def normalize_llm_gateway_mode(value: str) -> str:
    """Normalize the configured LLM gateway mode string."""
    return (value or "stub").strip().lower()


def normalize_result_export_language(value: str) -> str:
    """Normalize and validate the export language setting."""
    normalized = (value or "ru").strip().lower()
    if normalized not in {"ru", "en"}:
        raise ValueError("RESULT_EXPORT_LANGUAGE must be one of: ru, en")
    return normalized


def validate_positive_processing_timer(value: int) -> int:
    """Require processing lease timer values to be strictly positive."""
    if int(value) <= 0:
        raise ValueError("Processing lease intervals must be positive integers")
    return int(value)


def validate_positive_rate_limit(value: int) -> int:
    """Require rate-limit values to be strictly positive."""
    if int(value) <= 0:
        raise ValueError("Rate limit values must be positive integers")
    return int(value)


def validate_runtime_settings(settings) -> None:
    """Run fail-fast cross-field validation for loaded settings."""
    missing: list[str] = []

    external_agent_service_urls = [
        str(getattr(settings, "geo_intake_agent_service_url", None) or "").strip(),
        str(getattr(settings, "geo_spatial_planning_agent_service_url", None) or "").strip(),
        str(getattr(settings, "geo_vision_analysis_agent_service_url", None) or "").strip(),
    ]
    if any(external_agent_service_urls):
        if not external_agent_service_urls[0]:
            missing.append("GEO_INTAKE_AGENT_SERVICE_URL (required when external bounded agent services are enabled)")
        if not external_agent_service_urls[1]:
            missing.append(
                "GEO_SPATIAL_PLANNING_AGENT_SERVICE_URL (required when external bounded agent services are enabled)"
            )
        if not external_agent_service_urls[2]:
            missing.append(
                "GEO_VISION_ANALYSIS_AGENT_SERVICE_URL (required when external bounded agent services are enabled)"
            )
    elif settings.llm_provider in {"vertex", "gemini_structured"} and not settings.vertex_project:
        missing.append("VERTEX_PROJECT (required when LLM_PROVIDER is vertex or gemini_structured)")

    drive_folder_id = str(
        getattr(settings, "google_drive_folder_id", None)
        or getattr(settings, "google_drive_output_folder_id", None)
        or ""
    ).strip()
    chunk_map_folder_id = str(getattr(settings, "google_drive_chunk_map_folder_id", None) or "").strip()
    if drive_folder_id or chunk_map_folder_id:
        if not str(getattr(settings, "google_oauth_client_id", None) or "").strip():
            missing.append("GOOGLE_OAUTH_CLIENT_ID (required for Google Drive OAuth upload)")
        if not str(getattr(settings, "google_oauth_client_secret", None) or "").strip():
            missing.append("GOOGLE_OAUTH_CLIENT_SECRET (required for Google Drive OAuth upload)")
        if not str(getattr(settings, "google_oauth_refresh_token", None) or "").strip():
            missing.append("GOOGLE_OAUTH_REFRESH_TOKEN (required for Google Drive OAuth upload)")
        if not drive_folder_id:
            missing.append("GOOGLE_DRIVE_FOLDER_ID (required for Google Drive OAuth upload)")

    if settings.processing_lease_renew_interval_seconds >= settings.processing_lease_duration_seconds:
        missing.append("PROCESSING_LEASE_RENEW_INTERVAL_SECONDS must be lower than PROCESSING_LEASE_DURATION_SECONDS")
    if settings.processing_stale_reclaim_seconds < settings.processing_lease_duration_seconds:
        missing.append("PROCESSING_STALE_RECLAIM_SECONDS must be >= PROCESSING_LEASE_DURATION_SECONDS")

    if (
        is_production_like_environment(settings.environment)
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

"""Compatibility facade for runtime dependency factory helpers."""
from __future__ import annotations

from src.entrypoints.runtime_adapter_factories import (
    build_clock,
    build_geo_intake_agent,
    build_imagery_provider,
    build_llm_service,
    build_messaging_channel,
    build_object_storage,
    build_parcel_provider,
    build_region_resolver,
    build_result_export_settings_provider,
    build_result_exporter,
    build_scoring_settings_provider,
    build_vision_analyzer,
    build_vision_prompt_config_provider,
)
from src.entrypoints.runtime_infra_factories import (
    build_ingress_global_safety_limiter,
    build_ingress_rate_limiter,
    build_task_repository,
    is_test_environment,
)

__all__ = [
    "build_clock",
    "build_geo_intake_agent",
    "build_imagery_provider",
    "build_ingress_global_safety_limiter",
    "build_ingress_rate_limiter",
    "build_llm_service",
    "build_messaging_channel",
    "build_object_storage",
    "build_parcel_provider",
    "build_region_resolver",
    "build_result_export_settings_provider",
    "build_result_exporter",
    "build_scoring_settings_provider",
    "build_task_repository",
    "build_vision_analyzer",
    "build_vision_prompt_config_provider",
    "is_test_environment",
]

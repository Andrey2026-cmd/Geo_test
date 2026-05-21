"""Lazy runtime container for GeoProperty backend composition root."""
from __future__ import annotations

from src.entrypoints.runtime_adapter_factories import (
    build_clock,
    build_chunk_map_renderer,
    build_geo_intake_agent,
    build_image_annotator,
    build_imagery_provider,
    build_llm_service,
    build_messaging_channel,
    build_object_storage,
    build_parcel_provider,
    build_region_resolver,
    build_result_export_settings_provider,
    build_result_exporter,
    build_scoring_settings_provider,
    build_spatial_planning_agent,
    build_vision_analyzer,
    build_vision_prompt_config_provider,
)
from src.entrypoints.runtime_infra_factories import (
    build_ingress_global_safety_limiter,
    build_ingress_rate_limiter,
    build_region_chunk_map_repository,
    build_task_repository,
)
from src.services.geo_processing.ingress_orchestrator import GeoIngressOrchestrator

_CONTAINER_ATTR = "_runtime_container"


class RuntimeContainer:
    """Runtime-scoped dependency container with explicit lazy lifecycle."""

    def __init__(self, settings):
        self.settings = settings
        self._geo_ingress_orchestrator: GeoIngressOrchestrator | None = None
        self._ingress_rate_limiter = None
        self._ingress_global_rate_limiter = None
        self._messaging_channel = None
        self._task_repository = None
        self._clock = None
        self._geo_intake_agent = None
        self._region_resolver = None
        self._parcel_provider = None
        self._region_chunk_map_repository = None
        self._imagery_provider = None
        self._image_annotator = None
        self._chunk_map_renderer = None
        self._object_storage = None
        self._vision_prompt_config_provider = None
        self._vision_analyzer = None
        self._spatial_planning_agent = None
        self._scoring_settings_provider = None
        self._result_export_settings_provider = None
        self._result_exporter = None
        self._llm_service = None

    def get_geo_ingress_orchestrator(self) -> GeoIngressOrchestrator:
        """Return the active Geo-AI ingress orchestrator."""
        if self._geo_ingress_orchestrator is None:
            self._geo_ingress_orchestrator = GeoIngressOrchestrator(
                settings=self.settings,
                messaging_channel=self.get_messaging_channel(),
                task_repository=self.get_task_repository(),
                geo_intake_agent=self.get_geo_intake_agent(),
                region_resolver=self.get_region_resolver(),
                parcel_provider=self.get_parcel_provider(),
                region_chunk_map_repository=self.get_region_chunk_map_repository(),
                imagery_provider=self.get_imagery_provider(),
                image_annotator=self.get_image_annotator(),
                chunk_map_renderer=self.get_chunk_map_renderer(),
                object_storage=self.get_object_storage(),
                vision_analyzer=self.get_vision_analyzer(),
                spatial_planning_agent=self.get_spatial_planning_agent(),
                scoring_settings_provider=self.get_scoring_settings_provider(),
                result_export_settings_provider=self.get_result_export_settings_provider(),
                result_exporter=self.get_result_exporter(),
                clock=self.get_clock(),
            )
        return self._geo_ingress_orchestrator

    def get_messaging_channel(self):
        """Return the outbound Telegram messaging adapter."""
        if self._messaging_channel is None:
            self._messaging_channel = build_messaging_channel()
        return self._messaging_channel

    def get_task_repository(self):
        """Return the operational task state repository."""
        if self._task_repository is not None:
            return self._task_repository
        self._task_repository = build_task_repository(settings=self.settings)
        return self._task_repository

    def get_clock(self):
        """Return the runtime clock adapter."""
        if self._clock is None:
            self._clock = build_clock()
        return self._clock

    def get_llm_service(self):
        """Return the shared LLM service."""
        if self._llm_service is None:
            self._llm_service = build_llm_service(settings=self.settings)
        return self._llm_service

    def get_geo_intake_agent(self):
        """Return the active Geo intake agent."""
        if self._geo_intake_agent is None:
            self._geo_intake_agent = build_geo_intake_agent(llm_service=self.get_llm_service())
        return self._geo_intake_agent

    def get_region_resolver(self):
        """Return the official QLD region resolver."""
        if self._region_resolver is None:
            self._region_resolver = build_region_resolver(settings=self.settings)
        return self._region_resolver

    def get_parcel_provider(self):
        """Return the official QLD parcel provider."""
        if self._parcel_provider is None:
            self._parcel_provider = build_parcel_provider(settings=self.settings)
        return self._parcel_provider

    def get_region_chunk_map_repository(self):
        """Return the persistent repository for numbered region chunk maps."""
        if self._region_chunk_map_repository is None:
            self._region_chunk_map_repository = build_region_chunk_map_repository(settings=self.settings)
        return self._region_chunk_map_repository

    def get_imagery_provider(self):
        """Return the Queensland imagery provider."""
        if self._imagery_provider is None:
            self._imagery_provider = build_imagery_provider(settings=self.settings)
        return self._imagery_provider

    def get_image_annotator(self):
        """Return the backend-owned image annotation adapter."""
        if self._image_annotator is None:
            self._image_annotator = build_image_annotator()
        return self._image_annotator

    def get_chunk_map_renderer(self):
        """Return the backend-owned chunk map renderer."""
        if self._chunk_map_renderer is None:
            self._chunk_map_renderer = build_chunk_map_renderer()
        return self._chunk_map_renderer

    def get_object_storage(self):
        """Return the Google Drive object storage adapter."""
        if self._object_storage is None:
            self._object_storage = build_object_storage(settings=self.settings)
        return self._object_storage

    def get_vision_prompt_config_provider(self):
        """Return the read-only Google Sheets vision prompt config provider."""
        if self._vision_prompt_config_provider is None:
            self._vision_prompt_config_provider = build_vision_prompt_config_provider(settings=self.settings)
        return self._vision_prompt_config_provider

    def get_vision_analyzer(self):
        """Return the internal Geo vision analysis agent."""
        if self._vision_analyzer is None:
            self._vision_analyzer = build_vision_analyzer(
                llm_service=self.get_llm_service(),
                prompt_config_provider=self.get_vision_prompt_config_provider(),
                settings=self.settings,
            )
        return self._vision_analyzer

    def get_spatial_planning_agent(self):
        """Return the internal Geo spatial planning agent."""
        if self._spatial_planning_agent is None:
            self._spatial_planning_agent = build_spatial_planning_agent(
                llm_service=self.get_llm_service(),
                settings=self.settings,
            )
        return self._spatial_planning_agent

    def get_scoring_settings_provider(self):
        """Return the Google Sheets scoring settings provider."""
        if self._scoring_settings_provider is None:
            self._scoring_settings_provider = build_scoring_settings_provider(settings=self.settings)
        return self._scoring_settings_provider

    def get_result_exporter(self):
        """Return the customer-facing Google Sheets result exporter."""
        if self._result_exporter is None:
            self._result_exporter = build_result_exporter(settings=self.settings)
        return self._result_exporter

    def get_result_export_settings_provider(self):
        """Return the Google Sheets provider for result export presentation settings."""
        if self._result_export_settings_provider is None:
            self._result_export_settings_provider = build_result_export_settings_provider(settings=self.settings)
        return self._result_export_settings_provider

    def get_ingress_rate_limiter(self):
        """Return the per-source ingress limiter."""
        if self._ingress_rate_limiter is None:
            self._ingress_rate_limiter = build_ingress_rate_limiter(settings=self.settings)
        return self._ingress_rate_limiter

    def get_ingress_global_safety_limiter(self):
        """Return the global ingress safety limiter."""
        if self._ingress_global_rate_limiter is None:
            self._ingress_global_rate_limiter = build_ingress_global_safety_limiter(settings=self.settings)
        return self._ingress_global_rate_limiter


def runtime_container(settings) -> RuntimeContainer:
    """Return the runtime container cached on the loaded settings instance."""
    container = getattr(settings, _CONTAINER_ATTR, None)
    if container is None:
        container = RuntimeContainer(settings)
        setattr(settings, _CONTAINER_ATTR, container)
    return container

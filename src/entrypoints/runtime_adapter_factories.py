"""Factory helpers for stable runtime adapter construction."""
from __future__ import annotations

from src.adapters.annotation import PillowImageAnnotationAdapter
from src.adapters.geo_data.chunk_map import PillowChunkMapRenderer
from src.adapters.geo_data.qld_arcgis import QldArcgisParcelProvider, QldArcgisRegionResolver
from src.adapters.imagery.queensland_imagery import QueenslandImageryProvider
from src.adapters.messaging.telegram.telegram_messaging_adapter import TelegramMessagingAdapter
from src.adapters.spreadsheets.google_sheets import (
    GoogleSheetsResultExporter,
    GoogleSheetsResultExportSettingsProvider,
    GoogleSheetsScoringConfigProvider,
    GoogleSheetsVisionPromptConfigProvider,
)
from src.adapters.storage.google_drive import GoogleDriveObjectStorageAdapter
from src.llm.llm_service import LLMService
from src.runtime_agents.geo_intake_agent.llm_geo_intake_agent import LLMGeoIntakeAgent
from src.runtime_agents.geo_spatial_planning_agent import LLMGeoSpatialPlanningAgent
from src.runtime_agents.geo_vision_analysis_agent import LLMGeoVisionAnalysisAgent
from src.services.runtime.system_clock import SystemClock


def build_messaging_channel():
    """Build the outbound messaging adapter."""
    return TelegramMessagingAdapter()


def build_clock():
    """Build the runtime clock adapter."""
    return SystemClock()


def build_llm_service(*, settings):
    """Build the shared LLM service."""
    return LLMService(settings=settings)


def build_geo_intake_agent(*, llm_service):
    """Build the bounded runtime intake agent adapter."""
    return LLMGeoIntakeAgent(llm_service=llm_service)


def build_region_resolver(*, settings):
    """Build the official QLD region resolver."""
    return QldArcgisRegionResolver(settings=settings)


def build_parcel_provider(*, settings):
    """Build the official QLD parcel provider."""
    return QldArcgisParcelProvider(settings=settings)


def build_imagery_provider(*, settings):
    """Build the Queensland imagery provider."""
    return QueenslandImageryProvider(settings=settings)


def build_image_annotator():
    """Build the backend-owned image annotation adapter."""
    return PillowImageAnnotationAdapter()


def build_chunk_map_renderer():
    """Build the backend-owned chunk map renderer."""
    return PillowChunkMapRenderer()


def build_object_storage(*, settings):
    """Build the Google Drive object storage adapter."""
    return GoogleDriveObjectStorageAdapter(settings=settings)


def build_vision_prompt_config_provider(*, settings):
    """Build the read-only vision prompt config provider."""
    return GoogleSheetsVisionPromptConfigProvider(settings=settings)


def build_vision_analyzer(*, llm_service, prompt_config_provider, settings):
    """Build the runtime vision analysis agent adapter."""
    return LLMGeoVisionAnalysisAgent(
        llm_service=llm_service,
        prompt_config_provider=prompt_config_provider,
        min_interval_seconds=getattr(settings, "vision_analysis_min_interval_seconds", 1.0),
        request_timeout_seconds=getattr(settings, "vision_analysis_timeout_seconds", 60),
    )


def build_spatial_planning_agent(*, llm_service, settings):
    """Build the runtime Geo spatial planning agent adapter."""
    return LLMGeoSpatialPlanningAgent(
        llm_service=llm_service,
        request_timeout_seconds=getattr(settings, "vision_analysis_timeout_seconds", 90),
    )


def build_scoring_settings_provider(*, settings):
    """Build the Google Sheets scoring settings provider."""
    return GoogleSheetsScoringConfigProvider(settings=settings)


def build_result_exporter(*, settings):
    """Build the customer-facing Sheets exporter."""
    return GoogleSheetsResultExporter(settings=settings)


def build_result_export_settings_provider(*, settings):
    """Build the export presentation settings provider."""
    return GoogleSheetsResultExportSettingsProvider(settings=settings)

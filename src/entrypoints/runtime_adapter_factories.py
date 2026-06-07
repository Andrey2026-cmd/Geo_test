"""Factory helpers for stable runtime adapter construction."""
from __future__ import annotations

from src.adapters.annotation import PillowImageAnnotationAdapter
from src.adapters.geo_data.chunk_map import PillowChunkMapRenderer
from src.adapters.geo_data.qld_arcgis import QldArcgisParcelProvider, QldArcgisRegionResolver
from src.adapters.imagery.queensland_imagery import QueenslandImageryProvider
from src.adapters.messaging.telegram.telegram_messaging_adapter import TelegramMessagingAdapter
from src.adapters.ai.geo_intake_service import HttpGeoIntakeAgentAdapter
from src.adapters.ai.geo_spatial_planning_service import HttpGeoSpatialPlanningAgentAdapter
from src.adapters.ai.geo_vision_analysis_service import HttpGeoVisionAnalysisAgentAdapter
from src.adapters.spreadsheets.google_sheets import (
    GoogleSheetsResultExporter,
    GoogleSheetsResultExportSettingsProvider,
    GoogleSheetsScoringConfigProvider,
    GoogleSheetsVisionPromptConfigProvider,
)
from src.adapters.storage.google_drive import GoogleDriveObjectStorageAdapter
from src.services.runtime.system_clock import SystemClock


def build_messaging_channel():
    """Build the outbound messaging adapter."""
    return TelegramMessagingAdapter()


def build_clock():
    """Build the runtime clock adapter."""
    return SystemClock()
def build_geo_intake_agent(*, settings):
    """Build the external geo intake agent adapter."""
    return HttpGeoIntakeAgentAdapter(settings=settings)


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


def build_vision_analyzer(*, prompt_config_provider, settings):
    """Build the external runtime vision analysis agent adapter."""
    return HttpGeoVisionAnalysisAgentAdapter(
        settings=settings,
        prompt_config_provider=prompt_config_provider,
    )


def build_spatial_planning_agent(*, settings):
    """Build the external geo spatial planning agent adapter."""
    return HttpGeoSpatialPlanningAgentAdapter(settings=settings)


def build_scoring_settings_provider(*, settings):
    """Build the Google Sheets scoring settings provider."""
    return GoogleSheetsScoringConfigProvider(settings=settings)


def build_result_exporter(*, settings):
    """Build the customer-facing Sheets exporter."""
    return GoogleSheetsResultExporter(settings=settings)


def build_result_export_settings_provider(*, settings):
    """Build the export presentation settings provider."""
    return GoogleSheetsResultExportSettingsProvider(settings=settings)

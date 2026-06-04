"""Ports for Geo-AI processing use cases."""
from __future__ import annotations

from typing import Protocol

from src.domain.annotation import AnnotationObject
from src.domain.geo import (
    CadastralParcel,
    ChunkPuzzlePlanningResult,
    GeoIntakeInterpretation,
    MapFragment,
    OfficialRegion,
    ParcelLookupMatch,
    RegionChunkMap,
    RegionChunkPlanningResult,
    SpatialPlanningParcelCatalogEntry,
    SpatialPlanningValidationError,
)
from src.domain.imagery import ImageryFrame, ImageryRequest, VisionFinding
from src.domain.jobs import (
    ChunkReviewRow,
    FragmentReviewRow,
    ParcelReviewRow,
    SelectedChunkLotPlanRow,
    ProcessingJob,
    ResultRow,
    Stage1CandidateRow,
    Stage2ReviewRow,
)
from src.domain.scoring import ScoringConfig
from src.domain.vision_config import VisionPromptConfig


class MessagingChannelPort(Protocol):
    """Outbound messaging channel."""

    async def send_message(
        self,
        chat_id: str,
        text: str,
        *,
        reply_markup: dict[str, object] | None = None,
    ) -> None:
        """Send a message to a user-visible channel."""


class GeoIntakeAgentPort(Protocol):
    """Text interpretation agent boundary."""

    async def interpret(self, raw_text: str) -> GeoIntakeInterpretation:
        """Return a structured backend intent from raw user text."""


class RegionResolverPort(Protocol):
    """Official region resolver boundary."""

    async def resolve(self, candidate_name: str) -> list[OfficialRegion]:
        """Resolve a candidate name against official Queensland data."""


class ParcelProviderPort(Protocol):
    """Cadastral parcel provider boundary."""

    async def fetch_parcels(self, region: OfficialRegion) -> list[CadastralParcel]:
        """Fetch parcels inside an official region boundary."""

    async def lookup_parcels(self, query: str) -> list[ParcelLookupMatch]:
        """Find cadastral parcels globally by parcel id, lot/plan, or address query."""

    async def get_parcel_by_id(self, parcel_id: str) -> ParcelLookupMatch | None:
        """Load one parcel globally by its provider-specific parcel id."""


class ImageryProviderPort(Protocol):
    """Imagery provider boundary."""

    async def fetch_frame(self, request: ImageryRequest) -> ImageryFrame:
        """Fetch imagery for one fragment."""


class VisionAnalyzerPort(Protocol):
    """Vision analysis agent boundary."""

    async def analyze(
        self,
        frame: ImageryFrame,
        fragment: MapFragment,
        *,
        analysis_stage: str,
    ) -> list[VisionFinding]:
        """Analyze one image fragment and return parcel-level findings."""


class GeoSpatialPlanningAgentPort(Protocol):
    """Spatial planning agent boundary for chunk and puzzle grouping."""

    async def plan_region_chunks(
        self,
        *,
        image_bytes: bytes,
        image_mime_type: str,
        region_id: str,
        region_name: str,
        parcel_catalog: list[SpatialPlanningParcelCatalogEntry],
        constraints: dict[str, object],
        validation_errors: list[SpatialPlanningValidationError] | None = None,
    ) -> RegionChunkPlanningResult:
        """Group region parcels into backend-validatable client chunks."""

    async def plan_chunk_puzzle_fragments(
        self,
        *,
        image_bytes: bytes,
        image_mime_type: str,
        chunk_id: str,
        region_name: str,
        parcel_catalog: list[SpatialPlanningParcelCatalogEntry],
        constraints: dict[str, object],
        validation_errors: list[SpatialPlanningValidationError] | None = None,
    ) -> ChunkPuzzlePlanningResult:
        """Group selected chunk parcels into backend-validatable Stage 1 puzzle fragments."""


class VisionPromptConfigProviderPort(Protocol):
    """Read-only provider for customer-editable vision prompt config."""

    async def load_config(self) -> VisionPromptConfig:
        """Load the validated vision prompt configuration."""


class ScoringSettingsProviderPort(Protocol):
    """Scoring settings provider boundary."""

    async def load_config(self) -> ScoringConfig:
        """Load backend-owned scoring settings."""


class ImageAnnotationPort(Protocol):
    """Image annotation boundary."""

    async def annotate(self, frame: ImageryFrame, objects: list[AnnotationObject]) -> bytes:
        """Create an annotated image."""


class ObjectStoragePort(Protocol):
    """Object storage boundary."""

    async def store_bytes(self, path: str, content: bytes, content_type: str) -> str:
        """Store bytes and return a stable object URL."""


class ResultExporterPort(Protocol):
    """Customer-facing result export boundary."""

    async def export_rows(self, rows: list[ResultRow]) -> None:
        """Export parcel-level rows."""

    async def export_stage1_candidates(self, rows: list[Stage1CandidateRow]) -> None:
        """Export Stage 1 shortlisted candidate rows."""

    async def export_stage2_reviews(self, rows: list[Stage2ReviewRow]) -> None:
        """Export Stage 2 detailed review rows."""

    async def append_or_update_chunk_review_rows(self, rows: list[ChunkReviewRow]) -> None:
        """Export whole-chunk fragment review rows."""

    async def append_or_update_fragment_review_rows(self, rows: list[FragmentReviewRow]) -> None:
        """Export direct AI-fragment review rows."""

    async def append_or_update_parcel_review_rows(self, rows: list[ParcelReviewRow]) -> None:
        """Export direct parcel review rows."""

    async def append_or_update_selected_chunk_lot_plan_rows(self, rows: list[SelectedChunkLotPlanRow]) -> None:
        """Export selected chunk lot/plan list rows."""


class ResultExportSettingsProviderPort(Protocol):
    """Read-only provider for customer-editable result export settings."""

    async def load_language(self) -> str:
        """Load the active result export language code."""


class RegionChunkMapRepositoryPort(Protocol):
    """Persistent storage boundary for backend-owned region chunk maps."""

    async def save_chunk_map(self, chunk_map: RegionChunkMap) -> None:
        """Persist the canonical chunk map for one official region."""

    async def get_chunk_map(self, region_id: str) -> RegionChunkMap | None:
        """Load the canonical chunk map by official region id."""


class TaskStateRepositoryPort(Protocol):
    """Operational task state repository boundary."""

    async def save_job(self, job: ProcessingJob) -> None:
        """Persist task state."""

    async def get_job(self, job_id: str) -> ProcessingJob | None:
        """Load task state by ID."""

    async def find_latest_job_for_chat(self, chat_id: str) -> ProcessingJob | None:
        """Load the most recently updated job for a chat."""


class ChunkMapRendererPort(Protocol):
    """Renderer boundary for customer-visible numbered chunk map images."""

    async def render(
        self,
        chunk_map: RegionChunkMap,
        frame: ImageryFrame,
        parcels_by_id: dict[str, CadastralParcel],
    ) -> bytes:
        """Render the chunk map into a shareable image artifact."""


class IdempotencyPort(Protocol):
    """Idempotency guard boundary."""

    async def acquire(self, key: str) -> bool:
        """Return True when processing may proceed for the key."""


class ClockPort(Protocol):
    """Clock boundary for testable time."""

    def now_iso(self) -> str:
        """Return the current time as an ISO-8601 string."""

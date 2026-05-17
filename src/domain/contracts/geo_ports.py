"""Ports for Geo-AI processing use cases."""
from __future__ import annotations

from typing import Protocol

from src.domain.annotation import AnnotationObject
from src.domain.geo import CadastralParcel, MapFragment, OfficialRegion, RegionCandidate
from src.domain.imagery import ImageryFrame, ImageryRequest, VisionFinding
from src.domain.jobs import ProcessingJob, ResultRow
from src.domain.scoring import ScoringConfig


class MessagingChannelPort(Protocol):
    """Outbound messaging channel."""

    async def send_message(self, chat_id: str, text: str) -> None:
        """Send a message to a user-visible channel."""


class GeoIntakeAgentPort(Protocol):
    """Text interpretation agent boundary."""

    async def interpret(self, raw_text: str) -> list[RegionCandidate]:
        """Return candidate regions from raw user text."""


class RegionResolverPort(Protocol):
    """Official region resolver boundary."""

    async def resolve(self, candidate_name: str) -> list[OfficialRegion]:
        """Resolve a candidate name against official Queensland data."""


class ParcelProviderPort(Protocol):
    """Cadastral parcel provider boundary."""

    async def fetch_parcels(self, region: OfficialRegion) -> list[CadastralParcel]:
        """Fetch parcels inside an official region boundary."""


class ImageryProviderPort(Protocol):
    """Imagery provider boundary."""

    async def fetch_frame(self, request: ImageryRequest) -> ImageryFrame:
        """Fetch imagery for one fragment."""


class VisionAnalyzerPort(Protocol):
    """Vision analysis agent boundary."""

    async def analyze(self, frame: ImageryFrame, fragment: MapFragment) -> list[VisionFinding]:
        """Analyze one image fragment and return parcel-level findings."""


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


class TaskStateRepositoryPort(Protocol):
    """Operational task state repository boundary."""

    async def save_job(self, job: ProcessingJob) -> None:
        """Persist task state."""

    async def get_job(self, job_id: str) -> ProcessingJob | None:
        """Load task state by ID."""

    async def find_latest_job_for_chat(self, chat_id: str) -> ProcessingJob | None:
        """Load the most recently updated job for a chat."""


class IdempotencyPort(Protocol):
    """Idempotency guard boundary."""

    async def acquire(self, key: str) -> bool:
        """Return True when processing may proceed for the key."""


class ClockPort(Protocol):
    """Clock boundary for testable time."""

    def now_iso(self) -> str:
        """Return the current time as an ISO-8601 string."""

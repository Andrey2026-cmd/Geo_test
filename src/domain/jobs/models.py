"""Task state and result row domain models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProcessingStatus = Literal[
    "received",
    "awaiting_confirmation",
    "queued",
    "resolving_region",
    "fetching_parcels",
    "building_fragments",
    "fetching_imagery",
    "analyzing_imagery",
    "scoring",
    "annotating",
    "exporting",
    "completed",
    "failed",
    "partial",
    "cancelled",
]


class TaskError(BaseModel):
    """Structured task error recorded by backend-owned processing."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    stage: str = Field(min_length=1)
    recoverable: bool


class ProcessingJob(BaseModel):
    """Long-running Geo-AI task state."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(min_length=1)
    chat_id: str = Field(min_length=1)
    status: ProcessingStatus
    raw_user_input: str = Field(min_length=1)
    requested_regions: list[str] = Field(min_length=1)
    created_at: str = Field(min_length=1)
    updated_at: str = Field(min_length=1)
    errors: list[TaskError] = Field(default_factory=list)


class ResultRow(BaseModel):
    """Customer-facing Google Sheets row for one cadastral parcel."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    parcel_id: str = Field(min_length=1)
    coordinates: str = Field(min_length=1)
    found_features: str
    confidence: float = Field(ge=0, le=1)
    score: int = Field(ge=0)
    status: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    map_link: str | None = Field(default=None, min_length=1)
    source_image_link: str | None = Field(default=None, min_length=1)
    annotated_image_link: str | None = Field(default=None, min_length=1)

"""Geo vision analysis agent output contracts."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StrictBaseModel(BaseModel):
    """Base contract model with strict extra-field rejection."""

    model_config = ConfigDict(extra="forbid")


class ImageZoneContract(StrictBaseModel):
    """Structured evidence location emitted by geo_vision_analysis_agent."""

    x: float = Field(ge=0)
    y: float = Field(ge=0)
    # ADK schema generation currently rejects exclusiveMinimum for nested output fields.
    width: float = Field(ge=0)
    height: float = Field(ge=0)


class VisionFindingContract(StrictBaseModel):
    """Structured parcel-level finding emitted by geo_vision_analysis_agent."""

    feature_key: str = Field(min_length=1, max_length=128)
    confidence: float = Field(ge=0, le=1)
    evidence_description: str = Field(min_length=1, max_length=4000)
    image_zone: ImageZoneContract
    is_ambiguous: bool = False
    ambiguity_reason: str | None = Field(default=None, max_length=1000)


class ParcelAnalysisContract(StrictBaseModel):
    """Structured parcel-level payload emitted by geo_vision_analysis_agent."""

    parcel_id: str = Field(min_length=1, max_length=128)
    findings: list[VisionFindingContract] = Field(default_factory=list)
    parcel_summary: str = Field(min_length=1, max_length=4000)
    analysis_confidence: float = Field(ge=0, le=1)


class GeoVisionAnalysisAgentOutput(StrictBaseModel):
    """Unified structured output produced by the geo vision analysis agent."""

    fragment_id: str = Field(min_length=1, max_length=256)
    analysis_status: str = Field(min_length=1, max_length=64)
    parcels: list[ParcelAnalysisContract] = Field(default_factory=list)

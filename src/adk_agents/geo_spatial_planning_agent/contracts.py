"""Geo spatial planning agent output contracts."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StrictBaseModel(BaseModel):
    """Base contract model with strict extra-field rejection."""

    model_config = ConfigDict(extra="forbid")


class SpatialPlanningAssignmentContract(StrictBaseModel):
    """One parcel grouping emitted by geo_spatial_planning_agent."""

    chunk_id: str | None = Field(default=None, min_length=1, max_length=256)
    fragment_id: str | None = Field(default=None, min_length=1, max_length=256)
    assigned_parcel_ids: list[str] = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=4000)


class RegionChunkPlanningOutput(StrictBaseModel):
    """Structured output for region chunk planning."""

    planning_mode: str = Field(min_length=1, max_length=64)
    chunks: list[SpatialPlanningAssignmentContract] = Field(default_factory=list)
    unassigned_parcel_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ChunkPuzzlePlanningOutput(StrictBaseModel):
    """Structured output for chunk puzzle planning."""

    planning_mode: str = Field(min_length=1, max_length=64)
    fragments: list[SpatialPlanningAssignmentContract] = Field(default_factory=list)
    unassigned_parcel_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class GeoSpatialPlanningAgentOutput(StrictBaseModel):
    """Unified structured output for geo spatial planning runtime deployment."""

    planning_mode: str = Field(min_length=1, max_length=64)
    chunks: list[SpatialPlanningAssignmentContract] = Field(default_factory=list)
    fragments: list[SpatialPlanningAssignmentContract] = Field(default_factory=list)
    unassigned_parcel_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

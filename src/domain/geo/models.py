"""Strict geo domain models for parcel-aware processing."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SelectionMode = Literal["whole_chunk", "ai_fragment", "cadastral_parcel"]


class Coordinate(BaseModel):
    """Longitude/latitude coordinate in WGS84 unless otherwise stated."""

    model_config = ConfigDict(extra="forbid")

    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)


class RegionBoundary(BaseModel):
    """Official region boundary returned by a trusted geo data source."""

    model_config = ConfigDict(extra="forbid")

    geometry_type: Literal["polygon", "multipolygon"]
    rings: list[list[Coordinate]] = Field(min_length=1)
    source_crs: str = Field(min_length=1)


class RegionCandidate(BaseModel):
    """Candidate suburb/region before official user confirmation."""

    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1)
    official_name: str = Field(min_length=1)
    state: str = Field(default="QLD", min_length=2, max_length=8)
    confidence: float = Field(ge=0, le=1)
    source: str = Field(min_length=1)


class OfficialRegion(BaseModel):
    """Resolved official Queensland region used as processing input."""

    model_config = ConfigDict(extra="forbid")

    region_id: str = Field(min_length=1)
    official_name: str = Field(min_length=1)
    state: str = Field(default="QLD", min_length=2, max_length=8)
    boundary: RegionBoundary
    source: str = Field(min_length=1)


class ParcelGeometry(BaseModel):
    """Cadastral parcel geometry and centroid."""

    model_config = ConfigDict(extra="forbid")

    geometry_type: Literal["polygon", "multipolygon"]
    rings: list[list[Coordinate]] = Field(min_length=1)
    centroid: Coordinate
    source_crs: str = Field(min_length=1)


class CadastralParcel(BaseModel):
    """Cadastral parcel, the main result unit of the system."""

    model_config = ConfigDict(extra="forbid")

    parcel_id: str = Field(min_length=1)
    lot_plan: str | None = Field(default=None, min_length=1)
    address_text: str | None = Field(default=None, min_length=1)
    region_id: str = Field(min_length=1)
    geometry: ParcelGeometry
    source: str = Field(min_length=1)


class ParcelLookupMatch(BaseModel):
    """Global parcel lookup result with the parcel and its resolved locality name."""

    model_config = ConfigDict(extra="forbid")

    parcel: CadastralParcel
    region_name: str = Field(min_length=1)


class MapFragment(BaseModel):
    """Parcel-aware imagery fragment used for vision analysis."""

    model_config = ConfigDict(extra="forbid")

    fragment_id: str = Field(min_length=1)
    region_id: str = Field(min_length=1)
    parcel_ids: list[str] = Field(min_length=1)
    analysis_parcel_ids: list[str] = Field(min_length=1)
    deferred_parcel_ids: list[str] = Field(default_factory=list)
    bbox_min: Coordinate
    bbox_max: Coordinate
    target_width_px: int = Field(gt=0)
    target_height_px: int = Field(gt=0)


class RegionChunk(BaseModel):
    """Deterministic backend-owned chunk definition for one region subdivision."""

    model_config = ConfigDict(extra="forbid")

    chunk_id: str = Field(min_length=1)
    chunk_index: int = Field(ge=1)
    region_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    parcel_ids: list[str] = Field(min_length=1)
    parcel_count: int = Field(ge=1)
    bbox_min: Coordinate
    bbox_max: Coordinate
    status: Literal["not_started", "completed", "partial", "failed"] = "not_started"


class RegionChunkMap(BaseModel):
    """Persistent backend-owned region chunk map used for manual chunk selection."""

    model_config = ConfigDict(extra="forbid")

    region_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    chunk_layout_version: str = Field(min_length=1)
    total_parcel_count: int = Field(ge=0)
    chunk_count: int = Field(ge=0)
    chunks: list[RegionChunk] = Field(default_factory=list)
    map_image_link: str | None = Field(default=None, min_length=1)


class SpatialPlanningParcelCatalogEntry(BaseModel):
    """Compact parcel context entry passed from backend to geo_spatial_planning_agent."""

    model_config = ConfigDict(extra="forbid")

    parcel_id: str = Field(min_length=1)
    centroid: Coordinate
    bbox_min: Coordinate
    bbox_max: Coordinate
    approximate_area_m2: float = Field(ge=0)
    simplified_polygon: list[Coordinate] = Field(default_factory=list)
    lot_plan: str | None = Field(default=None, min_length=1)
    address_text: str | None = Field(default=None, min_length=1)


class SpatialPlanningAssignment(BaseModel):
    """One parcel-group assignment returned by geo_spatial_planning_agent."""

    model_config = ConfigDict(extra="forbid")

    group_id: str = Field(min_length=1)
    assigned_parcel_ids: list[str] = Field(min_length=1)
    reason: str = Field(min_length=1)


class SpatialPlanningValidationError(BaseModel):
    """Backend validation error passed back to the planning agent during replan."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1)
    parcel_id: str | None = Field(default=None, min_length=1)
    group_id: str | None = Field(default=None, min_length=1)
    message: str = Field(min_length=1)


class RegionChunkPlanningResult(BaseModel):
    """Structured region chunk planning output used before manual chunk selection."""

    model_config = ConfigDict(extra="forbid")

    planning_mode: Literal["region_chunk_planning"]
    chunks: list[SpatialPlanningAssignment] = Field(default_factory=list)
    unassigned_parcel_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ChunkPuzzlePlanningResult(BaseModel):
    """Structured Stage 1 puzzle planning output for one selected chunk."""

    model_config = ConfigDict(extra="forbid")

    planning_mode: Literal["chunk_puzzle_planning"]
    fragments: list[SpatialPlanningAssignment] = Field(default_factory=list)
    unassigned_parcel_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class GeoIntakeInterpretation(BaseModel):
    """Backend-consumable structured intent returned by geo_intake_agent."""

    model_config = ConfigDict(extra="forbid")

    intent: str = Field(min_length=1)
    raw_text: str = Field(min_length=1)
    region_candidates: list[RegionCandidate] = Field(default_factory=list)
    chunk_ids: list[int] = Field(default_factory=list)
    selection_mode: SelectionMode | None = None
    selected_fragment_index: int | None = Field(default=None, ge=1)
    selected_parcel_query: str | None = Field(default=None, min_length=1)
    needs_clarification: bool = False
    confirmation_text: str = Field(min_length=1)

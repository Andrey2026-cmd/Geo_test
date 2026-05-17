"""Strict geo domain models for parcel-aware processing."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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
    region_id: str = Field(min_length=1)
    geometry: ParcelGeometry
    source: str = Field(min_length=1)


class MapFragment(BaseModel):
    """Parcel-aware imagery fragment used for vision analysis."""

    model_config = ConfigDict(extra="forbid")

    fragment_id: str = Field(min_length=1)
    region_id: str = Field(min_length=1)
    parcel_ids: list[str] = Field(min_length=1)
    bbox_min: Coordinate
    bbox_max: Coordinate
    target_width_px: int = Field(gt=0)
    target_height_px: int = Field(gt=0)

"""Strict imagery and vision finding models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.domain.geo import Coordinate


class ImageryRequest(BaseModel):
    """Request for a source image covering one map fragment."""

    model_config = ConfigDict(extra="forbid")

    fragment_id: str = Field(min_length=1)
    bbox_min: Coordinate
    bbox_max: Coordinate
    width_px: int = Field(gt=0)
    height_px: int = Field(gt=0)


class ImageryFrame(BaseModel):
    """Fetched imagery metadata used by downstream analysis."""

    model_config = ConfigDict(extra="forbid")

    fragment_id: str = Field(min_length=1)
    image_uri: str = Field(min_length=1)
    provider: str = Field(min_length=1)
    content_type: str = Field(min_length=1)
    image_bytes: bytes = Field(min_length=1)
    width_px: int = Field(gt=0)
    height_px: int = Field(gt=0)
    captured_at: str | None = Field(default=None, min_length=1)


class ImageZone(BaseModel):
    """Image evidence location in normalized pixel coordinates."""

    model_config = ConfigDict(extra="forbid")

    zone_type: Literal["bbox"]
    x: float = Field(ge=0)
    y: float = Field(ge=0)
    width: float = Field(gt=0)
    height: float = Field(gt=0)


class VisionFeature(BaseModel):
    """Feature detected by the vision agent before backend scoring."""

    model_config = ConfigDict(extra="forbid")

    feature_key: str = Field(min_length=1)
    feature_label: str = Field(min_length=1)
    category: Literal["roof", "pool", "vegetation", "clutter", "vehicles", "temporary_structure", "maintenance"]


class VisionFinding(BaseModel):
    """Parcel-level visual finding returned by the vision agent."""

    model_config = ConfigDict(extra="forbid")

    parcel_id: str = Field(min_length=1)
    feature: VisionFeature
    confidence: float = Field(ge=0, le=1)
    evidence_description: str = Field(min_length=1)
    image_zone: ImageZone
    is_ambiguous: bool = False
    ambiguity_reason: str | None = Field(default=None, min_length=1)

"""Image annotation models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.domain.imagery import ImageZone


class AnnotationObject(BaseModel):
    """Drawable annotation instruction for a parcel finding."""

    model_config = ConfigDict(extra="forbid")

    parcel_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    zone: ImageZone
    severity: Literal["high", "medium", "low"]

"""Backend-owned scoring models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PriorityStatus = Literal["high_priority", "medium_priority", "low_priority", "no_action"]


class ScoringRule(BaseModel):
    """Configurable feature scoring rule loaded from Google Sheets."""

    model_config = ConfigDict(extra="forbid")

    feature_key: str = Field(min_length=1)
    weight: int = Field(ge=0)
    enabled: bool = True
    minimum_confidence: float = Field(default=0.0, ge=0, le=1)


class ScoringConfig(BaseModel):
    """Validated scoring configuration."""

    model_config = ConfigDict(extra="forbid")

    rules: list[ScoringRule] = Field(min_length=1)
    high_priority_threshold: int = Field(ge=0)
    medium_priority_threshold: int = Field(ge=0)


class ScoringResult(BaseModel):
    """Final backend scoring result for one parcel."""

    model_config = ConfigDict(extra="forbid")

    parcel_id: str = Field(min_length=1)
    score: int = Field(ge=0)
    status: PriorityStatus
    confidence: float = Field(ge=0, le=1)
    applied_feature_keys: list[str]
    explanation: str = Field(min_length=1)

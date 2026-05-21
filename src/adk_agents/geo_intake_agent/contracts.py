"""Geo intake agent output contracts."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StrictBaseModel(BaseModel):
    """Base contract model with strict extra-field rejection."""

    model_config = ConfigDict(extra="forbid")


class RegionCandidateContract(StrictBaseModel):
    """Structured region candidate emitted by geo_intake_agent."""

    display_name: str = Field(min_length=1, max_length=256)
    official_name: str = Field(min_length=1, max_length=256)
    state: str = Field(min_length=2, max_length=8)
    confidence: float = Field(ge=0, le=1)
    source: str = Field(min_length=1, max_length=128)


class GeoIntakeAgentOutput(StrictBaseModel):
    """Unified structured output produced by the geo intake agent."""

    intent: str = Field(min_length=1, max_length=128)
    raw_text: str = Field(min_length=1, max_length=4000)
    region_candidates: list[RegionCandidateContract] = Field(default_factory=list)
    chunk_ids: list[int] = Field(default_factory=list)
    selection_mode: str | None = Field(default=None, max_length=64)
    selected_fragment_index: int | None = Field(default=None, ge=1)
    selected_parcel_query: str | None = Field(default=None, max_length=512)
    needs_clarification: bool = False
    confirmation_text: str = Field(min_length=1, max_length=4000)

"""Editable vision prompt/config models loaded from Google Sheets."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


VisionFeatureCategory = Literal["roof", "pool", "vegetation", "clutter", "vehicles", "temporary_structure", "maintenance"]


class VisionFeatureCatalogEntry(BaseModel):
    """One customer-editable feature available to the vision agent."""

    model_config = ConfigDict(extra="forbid")

    feature_key: str = Field(min_length=1)
    feature_label: str = Field(min_length=1)
    category: VisionFeatureCategory
    enabled: bool = True
    stage1_enabled: bool = True
    stage2_enabled: bool = True
    prompt_description: str = Field(min_length=1)
    examples: str = ""
    negative_examples: str = ""
    annotation_label: str = Field(min_length=1)
    score_weight: int = Field(ge=0)
    min_confidence: float = Field(ge=0, le=1)


class VisionRule(BaseModel):
    """Named behavior rule injected into the vision prompt."""

    model_config = ConfigDict(extra="forbid")

    rule_key: str = Field(min_length=1)
    enabled: bool = True
    instruction: str = Field(min_length=1)


class VisionPromptConfig(BaseModel):
    """Validated customer-editable vision prompt configuration."""

    model_config = ConfigDict(extra="forbid")

    system_instruction: str = ""
    features: list[VisionFeatureCatalogEntry] = Field(min_length=1)
    rules: list[VisionRule] = Field(default_factory=list)

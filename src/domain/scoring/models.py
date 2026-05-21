"""Backend-owned scoring models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PriorityStatus = Literal["high_priority", "medium_priority", "low_priority", "no_action"]
ScreeningDecision = Literal["candidate", "screened_out"]
ReviewStage = Literal["stage1_screening", "stage2_detailed_review"]
AICertaintyDecision = Literal["clear_sign", "probable_sign", "human_review"]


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
    review_stage: ReviewStage = "stage1_screening"
    screening_decision: ScreeningDecision
    screening_reason: str = Field(min_length=1)


class Stage2ReviewResult(BaseModel):
    """Final detailed-review outcome for one shortlisted parcel."""

    model_config = ConfigDict(extra="forbid")

    parcel_id: str = Field(min_length=1)
    review_stage: ReviewStage = "stage2_detailed_review"
    stage1_candidate_signals: list[str] = Field(default_factory=list)
    stage2_final_signals: list[str] = Field(default_factory=list)
    ai_certainty_decision: AICertaintyDecision
    decision_reason: str = Field(min_length=1)
    uncertainty_comment: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)

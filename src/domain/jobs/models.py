"""Task state and result row domain models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProcessingStatus = Literal[
    "received",
    "awaiting_confirmation",
    "awaiting_region_input",
    "awaiting_chunk_input",
    "awaiting_fragment_input",
    "awaiting_cadastral_input",
    "awaiting_chunk_selection",
    "awaiting_selection_mode",
    "awaiting_direct_parcel_query",
    "awaiting_direct_parcel_confirmation",
    "queued",
    "resolving_region",
    "fetching_parcels",
    "building_fragments",
    "fetching_imagery",
    "analyzing_imagery",
    "scoring",
    "annotating",
    "exporting",
    "completed",
    "failed",
    "partial",
    "cancelled",
]


class TaskError(BaseModel):
    """Structured task error recorded by backend-owned processing."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    stage: str = Field(min_length=1)
    recoverable: bool


class ProcessingJob(BaseModel):
    """Long-running Geo-AI task state."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(min_length=1)
    chat_id: str = Field(min_length=1)
    status: ProcessingStatus
    raw_user_input: str = Field(min_length=1)
    requested_regions: list[str] = Field(min_length=1)
    confirmation_options: list[str] = Field(default_factory=list)
    confirmation_region_ids: list[str] = Field(default_factory=list)
    selected_region_name: str | None = Field(default=None, min_length=1)
    selected_region_id: str | None = Field(default=None, min_length=1)
    chunk_count: int | None = Field(default=None, ge=0)
    selected_chunk_ids: list[int] = Field(default_factory=list)
    selection_mode: str | None = Field(default=None, min_length=1)
    selected_fragment_index: int | None = Field(default=None, ge=1)
    selected_parcel_query: str | None = Field(default=None, min_length=1)
    selected_parcel_id: str | None = Field(default=None, min_length=1)
    selected_parcel_ids: list[str] = Field(default_factory=list)
    direct_parcel_candidate_ids: list[str] = Field(default_factory=list)
    direct_parcel_candidate_regions: list[str] = Field(default_factory=list)
    direct_parcel_candidate_labels: list[str] = Field(default_factory=list)
    total_fragments: int | None = Field(default=None, ge=0)
    batch_size: int | None = Field(default=None, ge=1)
    total_batches: int | None = Field(default=None, ge=0)
    completed_batches: int | None = Field(default=None, ge=0)
    current_batch_index: int | None = Field(default=None, ge=1)
    last_completed_batch_index: int | None = Field(default=None, ge=0)
    last_completed_fragment_index: int | None = Field(default=None, ge=0)
    failed_batch_index: int | None = Field(default=None, ge=1)
    batch_run_status: str | None = Field(default=None, min_length=1)
    stage1_total_parcel_count: int | None = Field(default=None, ge=0)
    stage1_processed_parcel_count: int | None = Field(default=None, ge=0)
    stage1_current_batch_parcel_count: int | None = Field(default=None, ge=0)
    stage1_last_batch_parcel_count: int | None = Field(default=None, ge=0)
    stage1_last_batch_candidate_count: int | None = Field(default=None, ge=0)
    chunk_map_link: str | None = Field(default=None, min_length=1)
    parcel_count: int | None = Field(default=None, ge=0)
    fragment_count: int | None = Field(default=None, ge=0)
    stage1_puzzle_fragment_count: int | None = Field(default=None, ge=0)
    source_image_link: str | None = Field(default=None, min_length=1)
    source_image_fragment_id: str | None = Field(default=None, min_length=1)
    stage1_planning_image_link: str | None = Field(default=None, min_length=1)
    preview_result_row_count: int | None = Field(default=None, ge=0)
    results_sheet_exported: bool = False
    stage1_candidate_count: int | None = Field(default=None, ge=0)
    stage2_review_count: int | None = Field(default=None, ge=0)
    direct_review_found: bool | None = Field(default=None)
    direct_review_priority: str | None = Field(default=None, min_length=1)
    direct_review_ai_score: int | None = Field(default=None, ge=0)
    direct_review_ai_confidence: float | None = Field(default=None, ge=0, le=1)
    direct_review_ai_certainty: str | None = Field(default=None, min_length=1)
    direct_review_found_features: str | None = Field(default=None, min_length=1)
    direct_review_decision_reason: str | None = Field(default=None, min_length=1)
    direct_review_uncertainty_comment: str | None = Field(default=None, min_length=1)
    stage1_sheet_exported: bool = False
    stage2_sheet_exported: bool = False
    created_at: str = Field(min_length=1)
    updated_at: str = Field(min_length=1)
    errors: list[TaskError] = Field(default_factory=list)


class ResultRow(BaseModel):
    """Customer-facing Google Sheets row for one cadastral parcel."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    parcel_id: str = Field(min_length=1)
    address_text: str = Field(min_length=1)
    coordinates: str = Field(min_length=1)
    found_features: str
    confidence: float = Field(ge=0, le=1)
    score: int = Field(ge=0)
    status: str = Field(min_length=1)
    review_stage: str = Field(min_length=1)
    candidate_decision: str = Field(min_length=1)
    candidate_reason: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    map_link: str | None = Field(default=None, min_length=1)
    source_image_link: str | None = Field(default=None, min_length=1)
    annotated_image_link: str | None = Field(default=None, min_length=1)


class Stage1CandidateRow(BaseModel):
    """Customer-facing Stage 1 screening row for candidate parcels only."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    parcel_id: str = Field(min_length=1)
    address_text: str = Field(min_length=1)
    chunk_id: str | None = Field(default=None, min_length=1)
    fragment_id: str | None = Field(default=None, min_length=1)
    coordinates: str | None = Field(default=None, min_length=1)
    ai_score: int | None = Field(default=None, ge=0)
    ai_confidence: float | None = Field(default=None, ge=0, le=1)
    found_features: str | None = Field(default=None, min_length=1)
    reason: str | None = Field(default=None, min_length=1)
    stage1_candidate_signals: str = Field(min_length=1)
    stage1_candidate_reason: str = Field(min_length=1)
    screening_confidence: float = Field(ge=0, le=1)
    status: str = Field(default="stage1_candidate", min_length=1)
    screening_image_status: str = Field(default="uploading", min_length=1)
    screening_image_link: str | None = Field(default=None, min_length=1)
    screening_image_error: str | None = Field(default=None, min_length=1)
    stage2_status: str = Field(default="pending", min_length=1)
    created_at: str | None = Field(default=None, min_length=1)
    updated_at: str | None = Field(default=None, min_length=1)
    idempotency_key: str | None = Field(default=None, min_length=1)
    sheet_row_number: int | None = Field(default=None, ge=1)


class Stage2ReviewRow(BaseModel):
    """Customer-facing Stage 2 detailed review row for shortlisted parcels."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    parcel_id: str = Field(min_length=1)
    address_text: str = Field(min_length=1)
    stage1_candidate_signals: str = Field(min_length=1)
    stage2_final_signals: str = Field(min_length=1)
    ai_certainty: str = Field(min_length=1)
    decision_reason: str = Field(min_length=1)
    uncertainty_comment: str = Field(min_length=1)
    screening_image_link: str | None = Field(default=None, min_length=1)
    detailed_review_image_link: str | None = Field(default=None, min_length=1)
    annotated_image_link: str | None = Field(default=None, min_length=1)
    idempotency_key: str = Field(min_length=1)
    sheet_row_number: int | None = Field(default=None, ge=1)


class ChunkReviewRow(BaseModel):
    """Customer-facing whole-chunk summary row for one processed fragment."""

    model_config = ConfigDict(extra="forbid")

    processed_at: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    review_mode: str = Field(min_length=1)
    chunk_id: str = Field(min_length=1)
    fragment_id: str = Field(min_length=1)
    fragment_label: str = Field(min_length=1)
    parcel_count: int = Field(ge=0)
    cadastral_addresses: str = ""
    parcel_ids: str = ""
    ai_summary: str = Field(min_length=1)
    found_features: str = ""
    candidate_parcel_count: int = Field(ge=0)
    candidate_addresses: str = ""
    high_priority_count: int = Field(ge=0)
    medium_priority_count: int = Field(ge=0)
    max_ai_score: int = Field(ge=0)
    avg_ai_confidence: float = Field(ge=0, le=1)
    map_link: str | None = Field(default=None, min_length=1)
    source_image_link: str | None = Field(default=None, min_length=1)
    annotated_image_link: str | None = Field(default=None, min_length=1)
    status: str = Field(min_length=1)
    error_message: str = ""
    idempotency_key: str = Field(min_length=1)
    sheet_row_number: int | None = Field(default=None, ge=1)


class FragmentReviewRow(BaseModel):
    """Customer-facing direct AI-fragment review row."""

    model_config = ConfigDict(extra="forbid")

    processed_at: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    review_mode: str = Field(min_length=1)
    chunk_id: str = Field(min_length=1)
    fragment_id: str = Field(min_length=1)
    fragment_label: str = Field(min_length=1)
    parcel_count: int = Field(ge=0)
    cadastral_addresses: str = ""
    parcel_ids: str = ""
    target_area_description: str = Field(min_length=1)
    ai_summary: str = Field(min_length=1)
    found_features: str = ""
    affected_parcel_ids: str = ""
    affected_addresses: str = ""
    ai_score: int = Field(ge=0)
    ai_confidence: float = Field(ge=0, le=1)
    ai_certainty: str = Field(min_length=1)
    decision_reason: str = Field(min_length=1)
    uncertainty_comment: str = ""
    map_link: str | None = Field(default=None, min_length=1)
    source_image_link: str | None = Field(default=None, min_length=1)
    detailed_review_image_link: str | None = Field(default=None, min_length=1)
    annotated_image_link: str | None = Field(default=None, min_length=1)
    status: str = Field(min_length=1)
    error_message: str = ""
    idempotency_key: str = Field(min_length=1)
    sheet_row_number: int | None = Field(default=None, ge=1)


class ParcelReviewRow(BaseModel):
    """Customer-facing direct cadastral parcel review row."""

    model_config = ConfigDict(extra="forbid")

    processed_at: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    review_mode: str = Field(min_length=1)
    chunk_id: str = Field(min_length=1)
    fragment_id: str = Field(min_length=1)
    parcel_id: str = Field(min_length=1)
    address_text: str = Field(min_length=1)
    coordinates: str = Field(min_length=1)
    ai_score: int = Field(ge=0)
    ai_confidence: float = Field(ge=0, le=1)
    ai_certainty: str = Field(min_length=1)
    final_status: str = Field(min_length=1)
    found_features: str = ""
    decision_reason: str = Field(min_length=1)
    uncertainty_comment: str = ""
    map_link: str | None = Field(default=None, min_length=1)
    source_image_link: str | None = Field(default=None, min_length=1)
    detailed_review_image_link: str | None = Field(default=None, min_length=1)
    annotated_image_link: str | None = Field(default=None, min_length=1)
    status: str = Field(min_length=1)
    error_message: str = ""
    idempotency_key: str = Field(min_length=1)
    sheet_row_number: int | None = Field(default=None, ge=1)


class SelectedChunkLotPlanRow(BaseModel):
    """Customer-facing selected-chunk lot/plan list row."""

    model_config = ConfigDict(extra="forbid")

    region_name: str = Field(min_length=1)
    chunk: str = Field(min_length=1)
    parcel_no: int = Field(ge=1)
    lot_plan: str = Field(min_length=1)
    address_text: str = Field(min_length=1)
    parcel_id: str = Field(min_length=1)
    status: str = Field(default="available", min_length=1)
    priority: str = ""
    stage1_score: int | None = Field(default=None, ge=0)
    stage1_confidence: float | None = Field(default=None, ge=0, le=1)
    stage2_result: str = ""
    drive_image_link: str | None = Field(default=None, min_length=1)
    sheet_link: str | None = Field(default=None, min_length=1)
    notes: str = ""
    idempotency_key: str = Field(min_length=1)
    sheet_row_number: int | None = Field(default=None, ge=1)

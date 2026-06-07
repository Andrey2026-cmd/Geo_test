"""Backend-owned two-stage region screening and detailed review pipeline."""
from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable

from src.domain.contracts.geo_ports import (
    ImageAnnotationPort,
    ImageryProviderPort,
    ObjectStoragePort,
    ResultExportSettingsProviderPort,
    ResultExporterPort,
    ScoringSettingsProviderPort,
    VisionAnalyzerPort,
)
from src.domain.geo import CadastralParcel, MapFragment
from src.domain.imagery import ImageryFrame
from src.domain.jobs import ProcessingJob, Stage1CandidateRow, TaskError
from src.domain.scoring import ScoringResult, Stage2ReviewResult
from src.use_cases.annotation import build_annotation_objects
from src.services.geo_processing.stage1_candidate_pipeline import (
    BufferedStage1SheetsWriter,
    DriveUploadQueue,
    Stage1UploadResult,
    build_stage1_candidate_row,
    chunk_stage1_fragments,
    stage1_batch_size,
)
from src.use_cases.fragment_processing import build_candidate_review_fragment
from src.use_cases.imagery import fetch_fragment_frame
from src.use_cases.result_export import build_chunk_review_rows, build_stage2_review_rows
from src.use_cases.scoring import evaluate_stage2_review, score_parcel_findings
from src.services.geo_processing.artifact_paths import build_stage2_processed_artifact_path

logger = logging.getLogger(__name__)

_MAX_STAGE2_CANDIDATES_PER_CHUNK = 30

BatchProgressCallback = Callable[[ProcessingJob], Awaitable[None]]


class WholeChunkBatchFailure(RuntimeError):
    """Non-recoverable batch failure with the latest persisted job snapshot."""

    def __init__(self, *, job: ProcessingJob, batch_index: int, stage: str, message: str) -> None:
        super().__init__(message)
        self.job = job
        self.batch_index = batch_index
        self.stage = stage

def _is_interface_mismatch_error(exc: Exception) -> bool:
    message = str(exc).lower()
    return "unexpected keyword argument" in message or "missing required positional argument" in message


def _is_non_recoverable_sheet_config_error(exc: Exception) -> bool:
    """Return True for Sheets config parsing errors that should stop the whole pipeline."""
    message = str(exc).lower()
    return (
        "could not convert string to float" in message
        or "invalid float value" in message
        or "visionfeaturecatalog is missing required columns" in message
        or "visionfeaturecatalog has no enabled features" in message
    )


async def run_two_stage_region_pipeline(
    *,
    job: ProcessingJob,
    region_name: str,
    parcels: list[CadastralParcel],
    execution_scope_id: str | None = None,
    source_image_link: str | None = None,
    source_image_fragment_id: str | None = None,
    imagery_provider: ImageryProviderPort,
    image_annotator: ImageAnnotationPort,
    object_storage: ObjectStoragePort,
    vision_analyzer: VisionAnalyzerPort,
    scoring_settings_provider: ScoringSettingsProviderPort,
    result_export_settings_provider: ResultExportSettingsProviderPort,
    result_exporter: ResultExporterPort,
    stage1_fragments: list[MapFragment] | None = None,
    selected_chunk_index: int | None = None,
    chunk_map_link: str | None = None,
    resume_from_batch_index: int | None = None,
    progress_callback: BatchProgressCallback | None = None,
    now_iso: str,
) -> ProcessingJob:
    """Run stage-1 parcel screening across the region, then stage-2 review for shortlisted parcels."""
    updated_job = job
    scope_id = str(execution_scope_id or job.selected_region_id or region_name)
    pipeline_started = time.perf_counter()
    if source_image_link is not None or source_image_fragment_id is not None:
        updated_job = updated_job.model_copy(
            update={
                "source_image_link": source_image_link,
                "source_image_fragment_id": source_image_fragment_id,
            }
        )
    export_language = await result_export_settings_provider.load_language()
    scoring_config = await scoring_settings_provider.load_config()
    if stage1_fragments is None:
        raise ValueError("stage1_fragments must be provided by the backend planner")
    stage1_fragments = list(stage1_fragments)
    total_stage1_parcels = sum(len(fragment.analysis_parcel_ids) for fragment in stage1_fragments)
    best_stage1_by_parcel: dict[str, ScoringResult] = {}
    screening_image_links_by_parcel: dict[str, str] = {}
    best_stage1_fragment_id_by_parcel: dict[str, str] = {}
    candidate_fragment_frames: dict[str, tuple[MapFragment, ImageryFrame]] = {}
    total_stage1_fragments = len(stage1_fragments)
    stage1_fragment_batches = chunk_stage1_fragments(stage1_fragments, batch_size=stage1_batch_size())
    total_stage1_batches = len(stage1_fragment_batches)
    start_batch_index = resume_from_batch_index or 1
    if start_batch_index < 1 or start_batch_index > max(total_stage1_batches, 1):
        raise ValueError("resume_from_batch_index is out of range for the available fragment batches")
    completed_batches_seed = max((start_batch_index - 1), 0)
    completed_stage1_parcels_seed = sum(
        len(fragment.analysis_parcel_ids)
        for batch in stage1_fragment_batches[: completed_batches_seed]
        for fragment in batch
    )
    stage1_candidate_count_seed = job.stage1_candidate_count or 0
    stage2_review_count_seed = min(job.stage2_review_count or 0, _MAX_STAGE2_CANDIDATES_PER_CHUNK)
    updated_job = updated_job.model_copy(
        update={
            "total_fragments": total_stage1_fragments,
            "batch_size": stage1_batch_size(),
            "total_batches": total_stage1_batches,
            "completed_batches": completed_batches_seed,
            "current_batch_index": start_batch_index if total_stage1_batches else None,
            "last_completed_batch_index": completed_batches_seed,
            "last_completed_fragment_index": min(completed_batches_seed * stage1_batch_size(), total_stage1_fragments),
            "failed_batch_index": None,
            "batch_run_status": "stage1_running" if total_stage1_batches else "completed",
            "stage1_total_parcel_count": total_stage1_parcels,
            "stage1_processed_parcel_count": completed_stage1_parcels_seed,
            "updated_at": now_iso,
        }
    )
    stage1_candidate_rows_by_parcel: dict[str, Stage1CandidateRow] = {}
    stage1_candidate_rows_by_number: dict[int, Stage1CandidateRow] = {}
    findings_by_fragment_id: dict[str, list] = {}
    scores_by_fragment_id: dict[str, list[ScoringResult]] = {}
    source_image_links_by_fragment_id: dict[str, str] = {}
    annotated_image_links_by_fragment_id: dict[str, str] = {}
    stage2_results: list[Stage2ReviewResult] = []
    detailed_review_links_by_parcel: dict[str, str] = {}
    annotated_links_by_parcel: dict[str, str] = {}
    stage2_selected_count = stage2_review_count_seed
    stage2_selected_parcel_ids_current_run: set[str] = set()
    sheets_writer = BufferedStage1SheetsWriter(result_exporter=result_exporter)
    drive_queue = DriveUploadQueue(object_storage=object_storage)
    stage1_started_at = time.perf_counter()
    logger.info(
        "STAGE1_STARTED",
        extra={
            "job_id": job.job_id,
            "chunk_id": execution_scope_id,
            "total_frames": total_stage1_fragments,
            "total_batches": total_stage1_batches,
            "analysis_stage": "stage1_screening",
        },
    )
    logger.info(
        "WHOLE_CHUNK_BATCH_CONVEYOR_STARTED",
        extra={
            "job_id": job.job_id,
            "chunk_id": execution_scope_id,
            "total_batches": total_stage1_batches,
            "total_lot_plans": total_stage1_parcels,
            "resume_from_batch_index": resume_from_batch_index,
        },
    )
    for batch_index, batch in enumerate(stage1_fragment_batches, start=1):
        if batch_index < start_batch_index:
            continue
        batch_started_at = time.perf_counter()
        batch_parcel_count = sum(len(fragment.analysis_parcel_ids) for fragment in batch)
        batch_rows_written = 0
        logger.info(
            "STAGE1_BATCH_STARTED",
            extra={
                "job_id": job.job_id,
                "chunk_id": execution_scope_id,
                "batch_index": batch_index,
                "total_batches": total_stage1_batches,
                "candidate_count_total": len(best_stage1_by_parcel),
                "analysis_stage": "stage1_screening",
            },
        )
        logger.info(
            "WHOLE_CHUNK_BATCH_STARTED",
            extra={
                "job_id": job.job_id,
                "chunk_id": execution_scope_id,
                "batch_index": batch_index,
                "total_batches": total_stage1_batches,
                "lot_plan_count": batch_parcel_count,
            },
        )
        batch_rows_by_fragment: dict[str, list] = {}
        batch_frames_by_fragment: dict[str, ImageryFrame] = {}
        batch_appended_rows: list[Stage1CandidateRow] = []
        batch_stage1_error_count = 0
        try:
            for offset, fragment in enumerate(batch, start=1):
                stage1_index = ((batch_index - 1) * stage1_batch_size()) + offset
                try:
                    frame_started_at = time.perf_counter()
                    logger.info(
                        "STAGE1_FRAME_STARTED",
                        extra={
                            "job_id": job.job_id,
                            "chunk_id": execution_scope_id,
                            "batch_index": batch_index,
                            "frame_index": stage1_index,
                            "total_frames": total_stage1_fragments,
                            "analysis_stage": "stage1_screening",
                            "analysis_parcel_count": len(fragment.analysis_parcel_ids),
                        },
                    )
                    logger.info(
                        "STAGE1_VISION_STARTED",
                        extra={
                            "job_id": job.job_id,
                            "chunk_id": execution_scope_id,
                            "batch_index": batch_index,
                            "frame_index": stage1_index,
                            "total_frames": total_stage1_fragments,
                            "analysis_stage": "stage1_screening",
                        },
                    )
                    frame = await fetch_fragment_frame(
                        fragment=fragment,
                        imagery_provider=imagery_provider,
                    )
                    findings = await vision_analyzer.analyze(frame, fragment, analysis_stage="stage1_screening")
                    findings_by_fragment_id[fragment.fragment_id] = findings
                    logger.info(
                        "STAGE1_VISION_DONE",
                        extra={
                            "job_id": job.job_id,
                            "chunk_id": execution_scope_id,
                            "batch_index": batch_index,
                            "frame_index": stage1_index,
                            "total_frames": total_stage1_fragments,
                            "analysis_stage": "stage1_screening",
                            "finding_count": len(findings),
                            "duration_ms": int((time.perf_counter() - frame_started_at) * 1000),
                        },
                    )
                    fragment_has_candidate = False
                    fragment_candidate_rows: list = []
                    fragment_scores: list[ScoringResult] = []
                    for parcel_id in fragment.analysis_parcel_ids:
                        scoring_result = score_parcel_findings(
                            parcel_id=parcel_id,
                            findings=[finding for finding in findings if finding.parcel_id == parcel_id],
                            config=scoring_config,
                        )
                        fragment_scores.append(scoring_result)
                        if scoring_result.screening_decision != "candidate":
                            continue
                        fragment_has_candidate = True
                        existing = best_stage1_by_parcel.get(parcel_id)
                        if _is_better_stage1_candidate(scoring_result, existing):
                            best_stage1_by_parcel[parcel_id] = scoring_result
                            best_stage1_fragment_id_by_parcel[parcel_id] = fragment.fragment_id
                        parcel = next(parcel for parcel in parcels if parcel.parcel_id == parcel_id)
                        candidate_row = build_stage1_candidate_row(
                            job_id=job.job_id,
                            region_name=region_name,
                            chunk_id=execution_scope_id,
                            fragment_id=fragment.fragment_id,
                            parcel=parcel,
                            result=scoring_result,
                            now_iso=now_iso,
                        )
                        fragment_candidate_rows.append(candidate_row)
                        batch_appended_rows.extend(await sheets_writer.queue(candidate_row))
                        logger.info(
                            "STAGE1_CANDIDATE_FOUND",
                            extra={
                                "job_id": job.job_id,
                                "region_name": region_name,
                                "chunk_id": execution_scope_id,
                                "batch_index": batch_index,
                                "fragment_id": fragment.fragment_id,
                                "parcel_id": parcel_id,
                                "candidate_count_total": len(best_stage1_by_parcel),
                                "analysis_stage": "stage1_screening",
                            },
                        )
                    if fragment_has_candidate:
                        candidate_fragment_frames[fragment.fragment_id] = (fragment, frame)
                        batch_rows_by_fragment[fragment.fragment_id] = fragment_candidate_rows
                        batch_frames_by_fragment[fragment.fragment_id] = frame
                    scores_by_fragment_id[fragment.fragment_id] = fragment_scores
                    logger.info(
                        "STAGE1_FRAME_DONE",
                        extra={
                            "job_id": job.job_id,
                            "chunk_id": execution_scope_id,
                            "batch_index": batch_index,
                            "frame_index": stage1_index,
                            "total_frames": total_stage1_fragments,
                            "analysis_stage": "stage1_screening",
                            "candidate_count": len(best_stage1_by_parcel),
                            "fragment_has_candidate": fragment_has_candidate,
                            "duration_ms": int((time.perf_counter() - frame_started_at) * 1000),
                        },
                    )
                except Exception as exc:
                    batch_stage1_error_count += 1
                    logger.exception(
                        "STAGE1_FRAME_FAILED",
                        extra={
                            "job_id": job.job_id,
                            "chunk_id": execution_scope_id,
                            "batch_index": batch_index,
                            "frame_index": stage1_index,
                            "total_frames": total_stage1_fragments,
                            "analysis_stage": "stage1_screening",
                            "error": str(exc),
                        },
                    )
                    if _is_interface_mismatch_error(exc) or _is_non_recoverable_sheet_config_error(exc):
                        failed_job = updated_job.model_copy(
                            update={
                                "failed_batch_index": batch_index,
                                "current_batch_index": batch_index,
                                "batch_run_status": "failed",
                                "updated_at": now_iso,
                            }
                        )
                        logger.exception(
                            "WHOLE_CHUNK_BATCH_FAILED",
                            extra={
                                "job_id": job.job_id,
                                "chunk_id": execution_scope_id,
                                "batch_index": batch_index,
                                "stage": "stage1_screening",
                                "error": str(exc),
                            },
                        )
                        if progress_callback is not None:
                            await progress_callback(failed_job)
                        raise WholeChunkBatchFailure(
                            job=failed_job,
                            batch_index=batch_index,
                            stage="stage1_screening",
                            message=str(exc),
                        ) from exc
                    updated_job = _append_error(
                        updated_job,
                        code="stage1_fragment_failed",
                        message=str(exc),
                        stage="stage1_screening",
                        now_iso=now_iso,
                    )
        finally:
            batch_appended_rows.extend(await sheets_writer.flush())

        batch_candidate_count = len(batch_appended_rows)
        if batch_appended_rows:
            batch_rows_written = len(batch_appended_rows)
            row_lookup_by_key = {row.idempotency_key: row for row in batch_appended_rows if row.idempotency_key}
            for fragment_id, candidate_rows in batch_rows_by_fragment.items():
                resolved_rows = []
                for candidate_row in candidate_rows:
                    resolved_row = row_lookup_by_key.get(candidate_row.idempotency_key or "")
                    if resolved_row is None:
                        continue
                    resolved_rows.append(resolved_row)
                    stage1_candidate_rows_by_parcel[resolved_row.parcel_id] = resolved_row
                    if resolved_row.sheet_row_number is not None:
                        stage1_candidate_rows_by_number[resolved_row.sheet_row_number] = resolved_row
                    logger.info(
                        "STAGE1_CANDIDATE_SHEET_QUEUED",
                        extra={
                            "job_id": job.job_id,
                            "region_name": region_name,
                            "chunk_id": execution_scope_id,
                            "fragment_id": fragment_id,
                            "parcel_id": resolved_row.parcel_id,
                            "sheets_rows_written": len(batch_appended_rows),
                            "analysis_stage": "stage1_screening",
                        },
                    )
                if resolved_rows:
                    drive_queue.enqueue(
                        job_id=job.job_id,
                        region_name=region_name,
                        chunk_index=selected_chunk_index,
                        fragment=candidate_fragment_frames[fragment_id][0],
                        frame_image_bytes=batch_frames_by_fragment[fragment_id].image_bytes,
                        content_type=batch_frames_by_fragment[fragment_id].content_type,
                        candidate_rows=resolved_rows,
                )
            logger.info(
                "STAGE1_BATCH_DONE",
                extra={
                    "job_id": job.job_id,
                    "chunk_id": execution_scope_id,
                    "batch_index": batch_index,
                    "total_batches": total_stage1_batches,
                    "candidate_count_batch": sum(len(rows) for rows in batch_rows_by_fragment.values()),
                    "candidate_count_total": len(best_stage1_by_parcel),
                    "drive_upload_queue_size": drive_queue.size,
                    "duration_ms": int((time.perf_counter() - batch_started_at) * 1000),
                    "analysis_stage": "stage1_screening",
                },
            )
        logger.info(
            "WHOLE_CHUNK_BATCH_STAGE1_DONE",
            extra={
                "job_id": job.job_id,
                "chunk_id": execution_scope_id,
                "batch_index": batch_index,
                "total_batches": total_stage1_batches,
                "lot_plan_count": batch_parcel_count,
                "candidate_count_batch": batch_candidate_count,
                "candidate_count_total": len(best_stage1_by_parcel),
                "duration_ms": int((time.perf_counter() - batch_started_at) * 1000),
            },
        )

        completed_uploads = await drive_queue.drain_completed()
        if completed_uploads:
            upload_errors = await _sync_stage1_upload_results(
                upload_results=completed_uploads,
                now_iso=now_iso,
                job=job,
                region_name=region_name,
                execution_scope_id=execution_scope_id,
                screening_image_links_by_parcel=screening_image_links_by_parcel,
                stage1_candidate_rows_by_number=stage1_candidate_rows_by_number,
                stage1_candidate_rows_by_parcel=stage1_candidate_rows_by_parcel,
                result_exporter=result_exporter,
            )
            if upload_errors:
                updated_job = _append_errors(updated_job, errors=upload_errors, now_iso=now_iso)

        remaining_stage2_slots = max(
            _MAX_STAGE2_CANDIDATES_PER_CHUNK - (stage2_selected_count + len(stage2_selected_parcel_ids_current_run)),
            0,
        )
        batch_stage2_candidates = sorted(
            (
                result
                for result in best_stage1_by_parcel.values()
                if best_stage1_fragment_id_by_parcel.get(result.parcel_id) in batch_rows_by_fragment
            ),
            key=lambda item: (-item.score, -item.confidence, item.parcel_id),
        )[:remaining_stage2_slots]
        batch_stage2_failed_count = 0
        if batch_stage2_candidates:
            logger.info(
                "WHOLE_CHUNK_BATCH_STAGE2_STARTED",
                extra={
                    "job_id": job.job_id,
                    "chunk_id": execution_scope_id,
                    "batch_index": batch_index,
                    "candidate_count_batch": len(batch_stage2_candidates),
                },
            )
            try:
                (
                    batch_stage2_results,
                    batch_review_links,
                    batch_annotated_links,
                    batch_stage2_errors,
                ) = await _run_stage2_candidate_batch(
                    job=job,
                    region_name=region_name,
                    parcels=parcels,
                    candidate_results=batch_stage2_candidates,
                    scope_id=scope_id,
                    imagery_provider=imagery_provider,
                    image_annotator=image_annotator,
                    object_storage=object_storage,
                    vision_analyzer=vision_analyzer,
                    scoring_config=scoring_config,
                    start_index=stage2_selected_count + len(stage2_results) + 1,
                    total_stage2_reviews=min(
                        _MAX_STAGE2_CANDIDATES_PER_CHUNK,
                        stage2_selected_count + len(stage2_selected_parcel_ids_current_run) + len(batch_stage2_candidates),
                    ),
                )
                if batch_stage2_errors:
                    updated_job = _append_errors(updated_job, errors=batch_stage2_errors, now_iso=now_iso)
            except Exception as exc:
                failed_job = updated_job.model_copy(
                    update={
                        "failed_batch_index": batch_index,
                        "current_batch_index": batch_index,
                        "batch_run_status": "failed",
                        "updated_at": now_iso,
                    }
                )
                logger.exception(
                    "WHOLE_CHUNK_BATCH_FAILED",
                    extra={
                        "job_id": job.job_id,
                        "chunk_id": execution_scope_id,
                        "batch_index": batch_index,
                        "stage": "stage2_detailed_review",
                        "error": str(exc),
                    },
                )
                if progress_callback is not None:
                    await progress_callback(failed_job)
                raise WholeChunkBatchFailure(
                    job=failed_job,
                    batch_index=batch_index,
                    stage="stage2_detailed_review",
                    message=str(exc),
                ) from exc
            batch_upload_results = await drive_queue.wait_all()
            if batch_upload_results:
                upload_errors = await _sync_stage1_upload_results(
                    upload_results=batch_upload_results,
                    now_iso=now_iso,
                    job=job,
                    region_name=region_name,
                    execution_scope_id=execution_scope_id,
                    screening_image_links_by_parcel=screening_image_links_by_parcel,
                    stage1_candidate_rows_by_number=stage1_candidate_rows_by_number,
                    stage1_candidate_rows_by_parcel=stage1_candidate_rows_by_parcel,
                    result_exporter=result_exporter,
                )
                if upload_errors:
                    updated_job = _append_errors(updated_job, errors=upload_errors, now_iso=now_iso)
            stage2_results.extend(batch_stage2_results)
            batch_stage2_failed_count = max(len(batch_stage2_candidates) - len(batch_stage2_results), 0)
            detailed_review_links_by_parcel.update(batch_review_links)
            annotated_links_by_parcel.update(batch_annotated_links)
            stage2_selected_parcel_ids_current_run.update(result.parcel_id for result in batch_stage2_candidates)
            batch_stage2_rows = build_stage2_review_rows(
                job_id=job.job_id,
                region_name=region_name,
                parcels=parcels,
                review_results=batch_stage2_results,
                screening_image_links_by_parcel=screening_image_links_by_parcel,
                detailed_review_image_links_by_parcel=batch_review_links,
                annotated_image_links_by_parcel=batch_annotated_links,
                export_language=export_language,
            )
            if batch_stage2_rows:
                await result_exporter.export_stage2_reviews(batch_stage2_rows)
            logger.info(
                "WHOLE_CHUNK_BATCH_STAGE2_DONE",
                extra={
                    "job_id": job.job_id,
                    "chunk_id": execution_scope_id,
                    "batch_index": batch_index,
                    "candidate_count_batch": len(batch_stage2_candidates),
                    "stage2_review_count_batch": len(batch_stage2_results),
                    "stage2_failed_count_batch": batch_stage2_failed_count,
                    "stage2_review_count_total": stage2_review_count_seed + len(stage2_results),
                },
            )
            if batch_stage2_failed_count:
                logger.warning(
                    "WHOLE_CHUNK_BATCH_STAGE2_PARTIAL_FAILED",
                    extra={
                        "job_id": job.job_id,
                        "chunk_id": execution_scope_id,
                        "batch_index": batch_index,
                        "candidate_count_batch": len(batch_stage2_candidates),
                        "stage2_failed_count_batch": batch_stage2_failed_count,
                    },
                )
        elif batch_stage1_error_count:
            logger.warning(
                "WHOLE_CHUNK_BATCH_STAGE2_SKIPPED_STAGE1_FAILED",
                extra={
                    "job_id": job.job_id,
                    "chunk_id": execution_scope_id,
                    "batch_index": batch_index,
                    "stage1_error_count": batch_stage1_error_count,
                    "status": "stage1_failed",
                },
            )
        else:
            logger.info(
                "WHOLE_CHUNK_BATCH_STAGE2_SKIPPED_NO_CANDIDATES",
                extra={
                    "job_id": job.job_id,
                    "chunk_id": execution_scope_id,
                    "batch_index": batch_index,
                    "candidate_count_batch": 0,
                    "status": "skipped_no_candidates",
                },
            )

        batch_chunk_review_rows = build_chunk_review_rows(
            processed_at=now_iso,
            job_id=job.job_id,
            region_name=region_name,
            chunk_id=scope_id,
            chunk_index=selected_chunk_index,
            fragments=batch,
            parcels=parcels,
            findings_by_fragment_id=findings_by_fragment_id,
            scores_by_fragment_id=scores_by_fragment_id,
            source_image_links_by_fragment_id=source_image_links_by_fragment_id,
            annotated_image_links_by_fragment_id=annotated_image_links_by_fragment_id,
            map_link=chunk_map_link,
            export_language=export_language,
        )
        if batch_chunk_review_rows:
            await result_exporter.append_or_update_chunk_review_rows(batch_chunk_review_rows)

        processed_fragments = min(batch_index * stage1_batch_size(), total_stage1_fragments)
        processed_parcels = min(
            total_stage1_parcels,
            completed_stage1_parcels_seed
            + sum(
                len(fragment.analysis_parcel_ids)
                for current_batch in stage1_fragment_batches[completed_batches_seed:batch_index]
                for fragment in current_batch
            ),
        )
        updated_job = updated_job.model_copy(
            update={
                "fragment_count": processed_fragments,
                "stage1_puzzle_fragment_count": processed_fragments,
                "stage1_candidate_count": stage1_candidate_count_seed + len(stage1_candidate_rows_by_parcel),
                "stage2_review_count": stage2_review_count_seed + len(stage2_results),
                "stage1_sheet_exported": (stage1_candidate_count_seed + len(stage1_candidate_rows_by_parcel)) > 0,
                "stage2_sheet_exported": (stage2_review_count_seed + len(stage2_results)) > 0,
                "completed_batches": batch_index,
                "current_batch_index": batch_index + 1 if batch_index < total_stage1_batches else batch_index,
                "last_completed_batch_index": batch_index,
                "last_completed_fragment_index": processed_fragments,
                "failed_batch_index": None,
                "batch_run_status": _batch_run_status(
                    is_last_batch=batch_index >= total_stage1_batches,
                    stage1_error_count=batch_stage1_error_count,
                    stage2_failed_count=batch_stage2_failed_count,
                    stage2_candidate_count=len(batch_stage2_candidates),
                ),
                "stage1_current_batch_parcel_count": batch_parcel_count,
                "stage1_last_batch_parcel_count": batch_parcel_count,
                "stage1_processed_parcel_count": processed_parcels,
                "stage1_last_batch_candidate_count": len(batch_appended_rows),
                "stage1_total_parcel_count": total_stage1_parcels,
                "updated_at": now_iso,
            }
        )
        if progress_callback is not None:
            await progress_callback(updated_job)

    remaining_uploads = await drive_queue.wait_all()
    if remaining_uploads:
        upload_errors = await _sync_stage1_upload_results(
            upload_results=remaining_uploads,
            now_iso=now_iso,
            job=job,
            region_name=region_name,
            execution_scope_id=execution_scope_id,
            screening_image_links_by_parcel=screening_image_links_by_parcel,
            stage1_candidate_rows_by_number=stage1_candidate_rows_by_number,
            stage1_candidate_rows_by_parcel=stage1_candidate_rows_by_parcel,
            result_exporter=result_exporter,
        )
        if upload_errors:
            updated_job = _append_errors(updated_job, errors=upload_errors, now_iso=now_iso)

    stage1_candidate_results = sorted(
        best_stage1_by_parcel.values(),
        key=lambda item: (-item.score, -item.confidence, item.parcel_id),
    )[:_MAX_STAGE2_CANDIDATES_PER_CHUNK]
    stage1_rows = list(stage1_candidate_rows_by_number.values())
    selected_parcel_ids = {result.parcel_id for result in stage1_candidate_results}
    stage1_rows_to_update: list[Stage1CandidateRow] = []
    for row in stage1_candidate_rows_by_parcel.values():
        if row.parcel_id in stage2_selected_parcel_ids_current_run:
            stage2_status = "completed"
        elif row.parcel_id in selected_parcel_ids:
            stage2_status = "selected"
        else:
            stage2_status = "deferred_by_limit"
        stage1_rows_to_update.append(
            row.model_copy(
                update={
                    "stage2_status": stage2_status,
                    "updated_at": now_iso,
                }
            )
        )
    if stage1_rows_to_update:
        await result_exporter.update_stage1_candidates(stage1_rows_to_update)
        for row in stage1_rows_to_update:
            stage1_candidate_rows_by_parcel[row.parcel_id] = row
            if row.sheet_row_number is not None:
                stage1_candidate_rows_by_number[row.sheet_row_number] = row
    logger.info(
        "STAGE1_CANDIDATES_SELECTED_FOR_STAGE2",
        extra={
            "job_id": job.job_id,
            "chunk_id": execution_scope_id,
            "candidate_count_total": len(stage1_candidate_results),
            "stage2_selected_count": stage2_selected_count + len(stage2_selected_parcel_ids_current_run),
            "stage2_deferred_count": max(len(stage1_candidate_rows_by_parcel) - len(selected_parcel_ids), 0),
            "analysis_stage": "stage1_screening",
        },
    )

    logger.info(
        "STAGE1_TO_STAGE2_HANDOFF",
        extra={
            "job_id": job.job_id,
            "chunk_id": execution_scope_id,
            "candidate_count": stage2_selected_count + len(stage2_selected_parcel_ids_current_run),
            "analysis_stage": "stage1_screening",
            "duration_ms": int((time.perf_counter() - stage1_started_at) * 1000),
        },
    )

    logger.info(
        "STAGE1_DONE",
        extra={
            "job_id": job.job_id,
            "chunk_id": execution_scope_id,
            "analysis_stage": "stage1_screening",
            "fragment_count": len(stage1_fragments),
            "candidate_count": len(stage1_rows),
            "duration_ms": int((time.perf_counter() - stage1_started_at) * 1000),
        },
    )
    stage2_started_at = time.perf_counter()

    logger.info(
        "STAGE2_DONE",
        extra={
            "job_id": job.job_id,
            "chunk_id": execution_scope_id,
            "analysis_stage": "stage2_detailed_review",
            "candidate_count": len(stage1_rows),
            "finding_count": stage2_review_count_seed + len(stage2_results),
            "duration_ms": int((time.perf_counter() - stage2_started_at) * 1000),
        },
    )
    logger.info(
        "WHOLE_CHUNK_CONVEYOR_DONE",
        extra={
            "job_id": job.job_id,
            "chunk_id": execution_scope_id,
            "total_batches": total_stage1_batches,
            "total_lot_plans": total_stage1_parcels,
            "candidate_count_total": stage1_candidate_count_seed + len(stage1_candidate_rows_by_parcel),
            "stage2_review_count_total": stage2_review_count_seed + len(stage2_results),
            "duration_ms": int((time.perf_counter() - pipeline_started) * 1000),
        },
    )
    return updated_job.model_copy(
        update={
            "status": "completed" if not updated_job.errors else "partial",
            "fragment_count": len(stage1_fragments),
            "total_fragments": len(stage1_fragments),
            "stage1_puzzle_fragment_count": len(stage1_fragments),
            "stage1_candidate_count": stage1_candidate_count_seed + len(stage1_candidate_rows_by_parcel),
            "stage2_review_count": stage2_review_count_seed + len(stage2_results),
            "stage1_sheet_exported": (stage1_candidate_count_seed + len(stage1_candidate_rows_by_parcel)) > 0,
            "stage2_sheet_exported": (stage2_review_count_seed + len(stage2_results)) > 0,
            "results_sheet_exported": bool(stage1_fragments),
            "preview_result_row_count": len(stage1_fragments),
            "completed_batches": total_stage1_batches,
            "current_batch_index": total_stage1_batches if total_stage1_batches else None,
            "last_completed_batch_index": total_stage1_batches,
            "last_completed_fragment_index": len(stage1_fragments),
            "failed_batch_index": None,
            "batch_run_status": "completed" if not updated_job.errors else "partial",
            "updated_at": now_iso,
        }
    )


async def _run_stage2_candidate_batch(
    *,
    job: ProcessingJob,
    region_name: str,
    parcels: list[CadastralParcel],
    candidate_results: list[ScoringResult],
    scope_id: str,
    imagery_provider: ImageryProviderPort,
    image_annotator: ImageAnnotationPort,
    object_storage: ObjectStoragePort,
    vision_analyzer: VisionAnalyzerPort,
    scoring_config,
    start_index: int,
    total_stage2_reviews: int,
) -> tuple[list[Stage2ReviewResult], dict[str, str], dict[str, str], list[TaskError]]:
    """Run Stage 2 review for one selected candidate batch."""
    stage2_results: list[Stage2ReviewResult] = []
    detailed_review_links_by_parcel: dict[str, str] = {}
    annotated_links_by_parcel: dict[str, str] = {}
    stage2_errors: list[TaskError] = []
    for offset, candidate_result in enumerate(candidate_results, start=start_index):
        try:
            candidate_started_at = time.perf_counter()
            logger.info(
                "STAGE2_CANDIDATE_STARTED",
                extra={
                    "job_id": job.job_id,
                    "chunk_id": scope_id,
                    "candidate_count": total_stage2_reviews,
                    "parcel_id": candidate_result.parcel_id,
                    "frame_index": offset,
                    "total_frames": total_stage2_reviews,
                    "analysis_stage": "stage2_detailed_review",
                },
            )
            logger.info(
                "STAGE2_VISION_STARTED",
                extra={
                    "job_id": job.job_id,
                    "chunk_id": scope_id,
                    "parcel_id": candidate_result.parcel_id,
                    "frame_index": offset,
                    "total_frames": total_stage2_reviews,
                    "analysis_stage": "stage2_detailed_review",
                },
            )
            fragment = build_candidate_review_fragment(
                region_id=scope_id,
                target_parcel_id=candidate_result.parcel_id,
                parcels=parcels,
            )
            frame = await fetch_fragment_frame(
                fragment=fragment,
                imagery_provider=imagery_provider,
            )
            findings = await vision_analyzer.analyze(frame, fragment, analysis_stage="stage2_detailed_review")
            logger.info(
                "STAGE2_VISION_DONE",
                extra={
                    "job_id": job.job_id,
                    "chunk_id": scope_id,
                    "parcel_id": candidate_result.parcel_id,
                    "frame_index": offset,
                    "total_frames": total_stage2_reviews,
                    "analysis_stage": "stage2_detailed_review",
                    "finding_count": len(findings),
                    "duration_ms": int((time.perf_counter() - candidate_started_at) * 1000),
                },
            )
            target_findings = [finding for finding in findings if finding.parcel_id == candidate_result.parcel_id]
            artifact_bytes = frame.image_bytes
            artifact_content_type = frame.content_type
            if target_findings:
                annotation_bytes = await image_annotator.annotate(
                    frame,
                    build_annotation_objects(findings=target_findings),
                )
                artifact_bytes = annotation_bytes
                artifact_content_type = "image/jpeg"
            artifact_link = await object_storage.store_bytes(
                path=build_stage2_processed_artifact_path(
                    region_name=region_name,
                    chunk_index=job.selected_chunk_ids[0] if job.selected_chunk_ids else None,
                    parcel_id=candidate_result.parcel_id,
                ),
                content=artifact_bytes,
                content_type=artifact_content_type,
            )
            if target_findings:
                annotated_links_by_parcel[candidate_result.parcel_id] = artifact_link
            stage2_results.append(
                evaluate_stage2_review(
                    parcel_id=candidate_result.parcel_id,
                    stage1_candidate_signals=candidate_result.applied_feature_keys,
                    findings=target_findings,
                    config=scoring_config,
                )
            )
            detailed_review_links_by_parcel[candidate_result.parcel_id] = artifact_link
            logger.info(
                "STAGE2_CANDIDATE_DONE",
                extra={
                    "job_id": job.job_id,
                    "chunk_id": scope_id,
                    "parcel_id": candidate_result.parcel_id,
                    "frame_index": offset,
                    "total_frames": total_stage2_reviews,
                    "analysis_stage": "stage2_detailed_review",
                    "annotated": candidate_result.parcel_id in annotated_links_by_parcel,
                    "duration_ms": int((time.perf_counter() - candidate_started_at) * 1000),
                },
            )
        except Exception as exc:
            logger.exception(
                "STAGE2_CANDIDATE_FAILED",
                extra={
                    "job_id": job.job_id,
                    "chunk_id": scope_id,
                    "parcel_id": candidate_result.parcel_id,
                    "frame_index": offset,
                    "total_frames": total_stage2_reviews,
                    "analysis_stage": "stage2_detailed_review",
                    "error": str(exc),
                },
            )
            if _is_interface_mismatch_error(exc) or _is_non_recoverable_sheet_config_error(exc):
                raise
            stage2_errors.append(
                TaskError(
                    code="stage2_candidate_failed",
                    message=(
                        f"Parcel {candidate_result.parcel_id} detailed review failed: {str(exc) or type(exc).__name__}"
                    ),
                    stage="stage2_detailed_review",
                    recoverable=True,
                )
            )
    return stage2_results, detailed_review_links_by_parcel, annotated_links_by_parcel, stage2_errors


def _is_better_stage1_candidate(candidate: ScoringResult, existing: ScoringResult | None) -> bool:
    if existing is None:
        return True
    return (candidate.score, candidate.confidence, len(candidate.applied_feature_keys), candidate.parcel_id) > (
        existing.score,
        existing.confidence,
        len(existing.applied_feature_keys),
        existing.parcel_id,
    )


def _batch_run_status(
    *,
    is_last_batch: bool,
    stage1_error_count: int,
    stage2_failed_count: int,
    stage2_candidate_count: int,
) -> str:
    """Return the user-facing batch status without masking failed analysis as a clean skip."""
    if stage1_error_count:
        return "stage1_failed"
    if stage2_failed_count:
        return "stage2_failed"
    if is_last_batch:
        return "completed"
    if stage2_candidate_count == 0:
        return "skipped_no_candidates"
    return "running"


def _append_error(
    job: ProcessingJob,
    *,
    code: str,
    message: str,
    stage: str,
    now_iso: str,
) -> ProcessingJob:
    return job.model_copy(
        update={
            "errors": [
                *job.errors,
                TaskError(
                    code=code,
                    message=message,
                    stage=stage,
                    recoverable=True,
                ),
            ],
            "updated_at": now_iso,
        }
    )


def _append_errors(job: ProcessingJob, *, errors: list[TaskError], now_iso: str) -> ProcessingJob:
    """Append recoverable batch errors without losing previously recorded failures."""
    if not errors:
        return job
    return job.model_copy(update={"errors": [*job.errors, *errors], "updated_at": now_iso})


async def _sync_stage1_upload_results(
    *,
    upload_results: list[Stage1UploadResult],
    now_iso: str,
    job: ProcessingJob,
    region_name: str,
    execution_scope_id: str | None,
    screening_image_links_by_parcel: dict[str, str],
    stage1_candidate_rows_by_number: dict[int, Stage1CandidateRow],
    stage1_candidate_rows_by_parcel: dict[str, Stage1CandidateRow],
    result_exporter: ResultExporterPort,
) -> list[TaskError]:
    """Backfill completed Stage 1 upload results into Sheets and local pipeline state."""
    rows_to_update: list[Stage1CandidateRow] = []
    upload_errors: list[TaskError] = []
    for upload_result in upload_results:
        if upload_result.link is not None:
            for parcel_id in upload_result.parcel_ids:
                screening_image_links_by_parcel[parcel_id] = upload_result.link
        elif upload_result.error_message:
            upload_errors.append(
                TaskError(
                    code="stage1_screening_image_upload_failed",
                    message=(
                        f"Fragment {upload_result.fragment_id} screening image upload failed for "
                        f"{len(upload_result.parcel_ids)} parcel(s): {upload_result.error_message}"
                    ),
                    stage="stage1_screening",
                    recoverable=True,
                )
            )
        for row_number in upload_result.row_numbers:
            if row_number <= 0:
                continue
            existing_row = stage1_candidate_rows_by_number.get(row_number)
            if existing_row is None:
                continue
            rows_to_update.append(
                existing_row.model_copy(
                    update={
                        "screening_image_status": upload_result.status,
                        "screening_image_link": upload_result.link,
                        "screening_image_error": upload_result.error_message,
                        "updated_at": now_iso,
                    }
                )
            )
    if not rows_to_update:
        return upload_errors
    await result_exporter.update_stage1_candidates(rows_to_update)
    for row in rows_to_update:
        stage1_candidate_rows_by_parcel[row.parcel_id] = row
        if row.sheet_row_number is not None:
            stage1_candidate_rows_by_number[row.sheet_row_number] = row
        logger.info(
            "STAGE1_CANDIDATE_SHEET_WRITTEN",
            extra={
                "job_id": job.job_id,
                "region_name": region_name,
                "chunk_id": execution_scope_id,
                "fragment_id": row.fragment_id,
                "parcel_id": row.parcel_id,
                "screening_image_status": row.screening_image_status,
                "analysis_stage": "stage1_screening",
            },
        )
    return upload_errors

"""Direct Stage 2 review pipeline for selected AI fragments or single parcels."""
from __future__ import annotations

import logging
import time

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
from src.domain.jobs import ProcessingJob, TaskError
from src.domain.scoring import ScoringResult, Stage2ReviewResult
from src.use_cases.annotation import build_annotation_objects
from src.use_cases.imagery import fetch_fragment_frame
from src.use_cases.result_export import build_fragment_review_row, build_parcel_review_row
from src.use_cases.scoring import evaluate_stage2_review, score_parcel_findings
from src.services.geo_processing.artifact_paths import (
    build_direct_review_fragment_artifact_path,
    build_direct_review_parcel_artifact_path,
)

logger = logging.getLogger(__name__)


async def run_direct_stage2_review_pipeline(
    *,
    job: ProcessingJob,
    region_name: str,
    parcels: list[CadastralParcel],
    review_fragment: MapFragment,
    imagery_provider: ImageryProviderPort,
    image_annotator: ImageAnnotationPort,
    object_storage: ObjectStoragePort,
    vision_analyzer: VisionAnalyzerPort,
    scoring_settings_provider: ScoringSettingsProviderPort,
    result_export_settings_provider: ResultExportSettingsProviderPort,
    result_exporter: ResultExporterPort,
    now_iso: str,
    source_image_link: str | None = None,
    source_image_fragment_id: str | None = None,
    planner_image_link: str | None = None,
    selection_mode: str | None = None,
) -> ProcessingJob:
    """Run Stage 2 detailed review directly without Stage 1 screening."""
    updated_job = job.model_copy(
        update={
            "status": "queued",
            "selected_region_name": region_name,
            "source_image_link": source_image_link,
            "source_image_fragment_id": source_image_fragment_id,
            "stage1_planning_image_link": planner_image_link,
            "selection_mode": selection_mode or job.selection_mode,
            "updated_at": now_iso,
        }
    )
    export_language = await result_export_settings_provider.load_language()
    scoring_config = await scoring_settings_provider.load_config()
    started_at = time.perf_counter()
    logger.info(
        "STAGE2_STARTED",
        extra={
            "job_id": job.job_id,
            "chunk_id": source_image_fragment_id,
            "candidate_count": len(review_fragment.analysis_parcel_ids),
            "analysis_stage": "stage2_detailed_review",
            "selection_mode": selection_mode or job.selection_mode,
        },
    )

    try:
        frame = await fetch_fragment_frame(
            fragment=review_fragment,
            imagery_provider=imagery_provider,
        )
    except Exception as exc:
        updated_job = _append_error(
            updated_job,
            code="stage2_imagery_preview_failed",
            message=str(exc),
            stage="stage2_detailed_review",
            now_iso=now_iso,
        )
        return updated_job.model_copy(update={"status": "failed", "updated_at": now_iso})

    try:
        findings = await vision_analyzer.analyze(frame, review_fragment, analysis_stage="stage2_detailed_review")
        review_results: list[Stage2ReviewResult] = []
        scoring_results: list[ScoringResult] = []
        detailed_review_links_by_parcel: dict[str, str] = {}
        stage2_started_at = time.perf_counter()
        logger.info(
            "STAGE2_VISION_DONE",
            extra={
                "job_id": job.job_id,
                "chunk_id": source_image_fragment_id,
                "analysis_stage": "stage2_detailed_review",
                "finding_count": len(findings),
            },
        )
        artifact_bytes = frame.image_bytes
        artifact_content_type = frame.content_type
        annotated_fragment_link: str | None = None
        if findings:
            annotation_bytes = await image_annotator.annotate(
                frame,
                build_annotation_objects(findings=findings),
            )
            artifact_bytes = annotation_bytes
            artifact_content_type = "image/jpeg"
        artifact_link = await object_storage.store_bytes(
            path=_build_processed_artifact_path(
                region_name=region_name,
                chunk_index=job.selected_chunk_ids[0] if job.selected_chunk_ids else None,
                selection_mode=selection_mode or job.selection_mode,
                selected_fragment_index=job.selected_fragment_index,
                selected_parcel_id=job.selected_parcel_id,
                review_fragment=review_fragment,
            ),
            content=artifact_bytes,
            content_type=artifact_content_type,
        )
        if findings:
            annotated_fragment_link = artifact_link
        for parcel_id in review_fragment.analysis_parcel_ids:
            target_findings = [finding for finding in findings if finding.parcel_id == parcel_id]
            scoring_results.append(
                score_parcel_findings(
                    parcel_id=parcel_id,
                    findings=target_findings,
                    config=scoring_config,
                )
            )
            review_results.append(
                evaluate_stage2_review(
                    parcel_id=parcel_id,
                    stage1_candidate_signals=[],
                    findings=target_findings,
                    config=scoring_config,
                )
            )
            detailed_review_links_by_parcel[parcel_id] = artifact_link
        if selection_mode == "ai_fragment":
            fragment_row = build_fragment_review_row(
                processed_at=now_iso,
                job_id=job.job_id,
                region_name=region_name,
                chunk_id=str(job.selected_chunk_ids[0]) if job.selected_chunk_ids else review_fragment.region_id,
                chunk_index=job.selected_chunk_ids[0] if job.selected_chunk_ids else None,
                fragment_index=job.selected_fragment_index,
                fragment=review_fragment,
                parcels=parcels,
                findings=findings,
                scoring_results=scoring_results,
                review_results=review_results,
                map_link=planner_image_link or source_image_link,
                source_image_link=source_image_link,
                detailed_review_image_link=artifact_link,
                annotated_image_link=annotated_fragment_link,
                export_language=export_language,
            )
            await result_exporter.append_or_update_fragment_review_rows([fragment_row])
            exported_row_count = 1
        else:
            parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
            scoring_by_parcel_id = {result.parcel_id: result for result in scoring_results}
            review_by_parcel_id = {result.parcel_id: result for result in review_results}
            if not job.selected_parcel_id or job.selected_parcel_id not in parcels_by_id:
                raise ValueError("Selected parcel id is missing for cadastral parcel review export")
            parcel_id = job.selected_parcel_id
            parcel_findings = [finding for finding in findings if finding.parcel_id == parcel_id]
            parcel_row = build_parcel_review_row(
                processed_at=now_iso,
                job_id=job.job_id,
                region_name=region_name,
                chunk_id=str(job.selected_chunk_ids[0]) if job.selected_chunk_ids else review_fragment.region_id,
                fragment_id=review_fragment.fragment_id,
                parcel=parcels_by_id[parcel_id],
                scoring_result=scoring_by_parcel_id[parcel_id],
                review_result=review_by_parcel_id[parcel_id],
                parcel_findings=parcel_findings,
                map_link=source_image_link or artifact_link,
                source_image_link=source_image_link or artifact_link,
                detailed_review_image_link=artifact_link,
                annotated_image_link=annotated_fragment_link,
                export_language=export_language,
            )
            await result_exporter.append_or_update_parcel_review_rows([parcel_row])
            exported_row_count = 1
            direct_review_found = scoring_by_parcel_id[parcel_id].status != "no_action"
            direct_review_priority = scoring_by_parcel_id[parcel_id].status

        logger.info(
            "STAGE2_DONE",
            extra={
                "job_id": job.job_id,
                "chunk_id": source_image_fragment_id,
                "analysis_stage": "stage2_detailed_review",
                "candidate_count": len(review_fragment.analysis_parcel_ids),
                "finding_count": exported_row_count,
                "duration_ms": int((time.perf_counter() - stage2_started_at) * 1000),
            },
        )
        return updated_job.model_copy(
            update={
                "status": "completed",
                "fragment_count": 0,
                "stage1_puzzle_fragment_count": 0,
                "stage1_candidate_count": 0,
                "stage2_review_count": len(review_results),
                "direct_review_found": direct_review_found if selection_mode != "ai_fragment" else None,
                "direct_review_priority": direct_review_priority if selection_mode != "ai_fragment" else None,
                "direct_review_ai_score": parcel_row.ai_score if selection_mode != "ai_fragment" else None,
                "direct_review_ai_confidence": parcel_row.ai_confidence if selection_mode != "ai_fragment" else None,
                "direct_review_ai_certainty": parcel_row.ai_certainty if selection_mode != "ai_fragment" else None,
                "direct_review_found_features": parcel_row.found_features if selection_mode != "ai_fragment" else None,
                "direct_review_decision_reason": parcel_row.decision_reason if selection_mode != "ai_fragment" else None,
                "direct_review_uncertainty_comment": parcel_row.uncertainty_comment if selection_mode != "ai_fragment" else None,
                "stage1_sheet_exported": False,
                "stage2_sheet_exported": False,
                "results_sheet_exported": exported_row_count > 0,
                "preview_result_row_count": exported_row_count,
                "source_image_link": artifact_link,
                "source_image_fragment_id": review_fragment.fragment_id,
                "updated_at": now_iso,
            }
        )
    except Exception as exc:
        updated_job = _append_error(
            updated_job,
            code="stage2_direct_review_failed",
            message=str(exc),
            stage="stage2_detailed_review",
            now_iso=now_iso,
        )
        return updated_job.model_copy(update={"status": "failed", "updated_at": now_iso})


def _build_direct_review_artifact_name(
    *,
    region_name: str,
    chunk_index: int | None,
    selection_mode: str | None,
    selected_fragment_index: int | None,
    selected_parcel_id: str | None,
) -> str:
    """Build a stable Drive artifact name for direct fragment or parcel review images."""
    safe_region_name = _safe_name(region_name)
    safe_chunk_suffix = f"_chunk_{chunk_index}" if chunk_index is not None else ""
    if selection_mode == "ai_fragment" and selected_fragment_index is not None:
        return f"{safe_region_name}{safe_chunk_suffix}_fragment_{selected_fragment_index}.png"
    if selection_mode == "cadastral_parcel" and selected_parcel_id:
        return f"{safe_region_name}{safe_chunk_suffix}_cadastre_{_safe_name(selected_parcel_id)}.png"
    return f"{safe_region_name}{safe_chunk_suffix}_review.png"


def _build_processed_artifact_path(
    *,
    region_name: str,
    chunk_index: int | None,
    selection_mode: str | None,
    selected_fragment_index: int | None,
    selected_parcel_id: str | None,
    review_fragment: MapFragment,
) -> str:
    """Return the single processed Drive image path for direct Stage 2 review."""
    if selection_mode == "ai_fragment":
        return build_direct_review_fragment_artifact_path(
            region_name=region_name,
            chunk_index=chunk_index,
            selected_fragment_index=selected_fragment_index,
        )
    parcel_id = selected_parcel_id or (
        review_fragment.analysis_parcel_ids[0] if review_fragment.analysis_parcel_ids else review_fragment.fragment_id
    )
    return build_direct_review_parcel_artifact_path(
        region_name=region_name,
        chunk_index=chunk_index,
        selected_parcel_id=parcel_id,
    )


def _build_direct_review_annotated_artifact_name(
    *,
    region_name: str,
    chunk_index: int | None,
    selection_mode: str | None,
    selected_fragment_index: int | None,
    selected_parcel_id: str | None,
) -> str:
    """Build the annotated artifact name next to the source review image."""
    base = _build_direct_review_artifact_name(
        region_name=region_name,
        chunk_index=chunk_index,
        selection_mode=selection_mode,
        selected_fragment_index=selected_fragment_index,
        selected_parcel_id=selected_parcel_id,
    )
    stem = base.rsplit(".", 1)[0]
    return f"{stem}_annotated.jpg"


def _build_direct_review_artifact_folder(*, region_name: str, selection_mode: str | None) -> str:
    """Return the region-owned Drive folder for direct fragment or parcel artifacts."""
    section = "Фрагмент" if selection_mode == "ai_fragment" else "Кадастр"
    return f"{_safe_name(region_name)}/{section}"


def _safe_name(value: str) -> str:
    """Return a filesystem-friendly display name without changing human readability."""
    normalized = str(value or "").strip()
    return normalized.replace("/", "_").replace("\\", "_")


def _append_error(
    job: ProcessingJob,
    *,
    code: str,
    message: str,
    stage: str,
    now_iso: str,
) -> ProcessingJob:
    """Append a structured backend-owned task error."""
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

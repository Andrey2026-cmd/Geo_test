"""Preview imagery analysis and export helpers for Geo-AI ingress orchestration."""
from __future__ import annotations

import logging

from src.domain.contracts.geo_ports import (
    ImageryProviderPort,
    ObjectStoragePort,
    ResultExportSettingsProviderPort,
    ResultExporterPort,
    ScoringSettingsProviderPort,
    VisionAnalyzerPort,
)
from src.domain.geo import CadastralParcel, MapFragment
from src.domain.jobs import ProcessingJob, TaskError
from src.use_cases.imagery import fetch_and_store_fragment_preview
from src.use_cases.result_export import build_result_rows
from src.use_cases.scoring import score_parcel_findings

logger = logging.getLogger(__name__)


async def run_preview_pipeline(
    *,
    job: ProcessingJob,
    region_name: str,
    parcels: list[CadastralParcel],
    preview_fragment: MapFragment,
    imagery_provider: ImageryProviderPort,
    object_storage: ObjectStoragePort,
    vision_analyzer: VisionAnalyzerPort,
    scoring_settings_provider: ScoringSettingsProviderPort,
    result_export_settings_provider: ResultExportSettingsProviderPort,
    result_exporter: ResultExporterPort,
    now_iso: str,
) -> ProcessingJob:
    """Fetch preview imagery, analyze it, and export parcel rows for the selected fragment."""
    updated_job = job

    try:
        frame, artifact_link = await fetch_and_store_fragment_preview(
            job_id=job.job_id,
            fragment=preview_fragment,
            imagery_provider=imagery_provider,
            object_storage=object_storage,
        )
        updated_job = updated_job.model_copy(
            update={
                "source_image_link": artifact_link,
                "source_image_fragment_id": preview_fragment.fragment_id,
                "updated_at": now_iso,
            }
        )
    except Exception as exc:
        return updated_job.model_copy(
            update={
                "errors": [
                    *updated_job.errors,
                    TaskError(
                        code="imagery_preview_failed",
                        message=str(exc),
                        stage="imagery_preview",
                        recoverable=True,
                    ),
                ],
                "updated_at": now_iso,
            }
        )

    try:
        findings = await vision_analyzer.analyze(frame, preview_fragment, analysis_stage="stage1_screening")
        scoring_config = await scoring_settings_provider.load_config()
        export_language = await result_export_settings_provider.load_language()
        parcel_ids = list(preview_fragment.analysis_parcel_ids)
        scoring_results = [
            score_parcel_findings(
                parcel_id=parcel_id,
                findings=[finding for finding in findings if finding.parcel_id == parcel_id],
                config=scoring_config,
            )
            for parcel_id in parcel_ids
        ]
        rows = build_result_rows(
            job_id=job.job_id,
            region_name=region_name,
            analysis_parcel_ids=parcel_ids,
            parcels=parcels,
            source_image_link=artifact_link,
            findings=findings,
            scoring_results=scoring_results,
            export_language=export_language,
        )
        logger.info(
            "geo_preview_analysis_summary",
            extra={
                "task": "geo_preview_analysis",
                "status": "completed",
                "job_id": job.job_id,
                "fragment_id": preview_fragment.fragment_id,
                "analysis_parcel_count": len(preview_fragment.analysis_parcel_ids),
                "vision_finding_count": len(findings),
                "scored_parcel_count": len(scoring_results),
                "result_row_count": len(rows),
                "result_export_language": export_language,
            },
        )
        if rows:
            await result_exporter.export_rows(rows)
        return updated_job.model_copy(
            update={
                "preview_result_row_count": len(rows),
                "results_sheet_exported": bool(rows),
                "updated_at": now_iso,
            }
        )
    except Exception as exc:
        return updated_job.model_copy(
            update={
                "errors": [
                    *updated_job.errors,
                    TaskError(
                        code="preview_result_export_failed",
                        message=str(exc),
                        stage="preview_result_export",
                        recoverable=True,
                    ),
                ],
                "updated_at": now_iso,
            }
        )

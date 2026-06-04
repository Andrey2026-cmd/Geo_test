"""Chunk selection mode flow for whole chunk or parcel review."""
from __future__ import annotations

import logging
import re

from src.domain.contracts.geo_ports import (
    ClockPort,
    GeoIntakeAgentPort,
    ImageAnnotationPort,
    ImageryProviderPort,
    MessagingChannelPort,
    ObjectStoragePort,
    ParcelProviderPort,
    RegionChunkMapRepositoryPort,
    RegionResolverPort,
    ResultExportSettingsProviderPort,
    ResultExporterPort,
    ScoringSettingsProviderPort,
    TaskStateRepositoryPort,
    VisionAnalyzerPort,
)
from src.domain.geo import CadastralParcel, Coordinate, MapFragment, OfficialRegion, RegionChunk
from src.domain.jobs import ProcessingJob
from src.domain.pipeline_status import PipelineResult
from src.services.geo_processing.chunk_flow import run_selected_chunks
from src.services.geo_processing.direct_parcel_messages import direct_parcel_completed_message
from src.services.geo_processing.direct_review_pipeline import run_direct_stage2_review_pipeline
from src.services.geo_processing.stage1_fragment_planner import build_stage1_fragments, sort_stage1_batch_parcels
from src.use_cases.fragment_processing import build_candidate_review_fragment
from src.use_cases.imagery import (
    fetch_and_store_selected_chunk_cadastre_preview,
    fetch_fragment_frame,
)
from src.use_cases.result_export import build_selected_chunk_lot_plan_rows
from src.services.geo_processing.messaging import send_message_safely
from src.use_cases.task_status import (
    build_chunk_cadastre_image_message,
    build_chunk_batch_progress_message,
    build_chunk_selection_keyboard,
    build_chunk_processing_started_message,
    build_failed_chunk_recovery_keyboard,
    build_return_only_keyboard,
    build_review_mode_keyboard,
    build_task_confirmed_message,
)

logger = logging.getLogger(__name__)


async def handle_chunk_mode_flow(
    *,
    job: ProcessingJob,
    raw_text: str,
    geo_intake_agent: GeoIntakeAgentPort,
    region_resolver: RegionResolverPort,
    parcel_provider: ParcelProviderPort,
    region_chunk_map_repository: RegionChunkMapRepositoryPort,
    imagery_provider: ImageryProviderPort,
    image_annotator: ImageAnnotationPort,
    object_storage: ObjectStoragePort,
    vision_analyzer: VisionAnalyzerPort,
    scoring_settings_provider: ScoringSettingsProviderPort,
    result_export_settings_provider: ResultExportSettingsProviderPort,
    result_exporter: ResultExporterPort,
    task_repository: TaskStateRepositoryPort,
    messaging_channel: MessagingChannelPort,
    clock: ClockPort,
    language: str = "ru",
) -> PipelineResult:
    """Handle chunk selection and mode selection for a previously prepared region."""
    if not job.selected_region_name:
        return PipelineResult(status="degraded", reply_text="Selected region is missing")

    selected_region = await _resolve_job_region(job, region_resolver)
    if selected_region is None:
        return PipelineResult(status="failed", reply_text="Selected region could not be resolved")

    chunk_map = await region_chunk_map_repository.get_chunk_map(selected_region.region_id)
    if chunk_map is None:
        return PipelineResult(status="failed", reply_text="Chunk map is missing for the selected region")

    if job.status == "awaiting_chunk_selection":
        chunk_ids = _extract_chunk_ids(raw_text)
        if not chunk_ids:
            sent, _job = await send_message_safely(
                messaging_channel=messaging_channel,
                task_repository=task_repository,
                clock=clock,
                chat_id=job.chat_id,
                text=_chunk_selection_prompt(language=language),
                reply_markup=build_chunk_selection_keyboard(language=language),
                context="chunk_selection_missing",
                job=job,
            )
            return PipelineResult(status="degraded" if not sent else "success", reply_text="Chunk selection required")

        selected_chunks = [chunk for chunk in chunk_map.chunks if chunk.chunk_index in set(chunk_ids)]
        if not selected_chunks:
            sent, _job = await send_message_safely(
                messaging_channel=messaging_channel,
                task_repository=task_repository,
                clock=clock,
                chat_id=job.chat_id,
                text=_chunk_selection_prompt(language=language),
                reply_markup=build_chunk_selection_keyboard(language=language),
                context="chunk_selection_invalid",
                job=job,
            )
            return PipelineResult(status="degraded" if not sent else "success", reply_text="Chunk selection invalid")

        pending_job = job.model_copy(
            update={
                "status": "awaiting_selection_mode",
                "selected_chunk_ids": sorted({chunk.chunk_index for chunk in selected_chunks}),
                "selection_mode": None,
                "selected_fragment_index": None,
                "selected_parcel_query": None,
                "selected_parcel_id": None,
                "selected_parcel_ids": [],
                "updated_at": clock.now_iso(),
            }
        )
        if len(selected_chunks) == 1:
            pending_job = await _prepare_selected_chunk_review_previews(
                job=pending_job,
                selected_region=selected_region,
                selected_chunk=selected_chunks[0],
                parcel_provider=parcel_provider,
                imagery_provider=imagery_provider,
                object_storage=object_storage,
                result_exporter=result_exporter,
                now_iso=clock.now_iso(),
            )
        await task_repository.save_job(pending_job)

        if len(selected_chunks) == 1 and pending_job.source_image_link:
            await send_message_safely(
                messaging_channel=messaging_channel,
                task_repository=task_repository,
                clock=clock,
                chat_id=job.chat_id,
                text=build_chunk_cadastre_image_message(pending_job, language=language),
                context="chunk_cadastre_preview_ready",
                job=pending_job,
            )
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=_chunk_mode_prompt(pending_job, language=language),
            reply_markup=build_review_mode_keyboard(language=language),
            context="chunk_mode_prompt",
            job=pending_job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Chunk mode selection requested" if sent else "Chunk mode prompt failed",
        )

    if job.status not in {"awaiting_selection_mode", "queued"}:
        return PipelineResult(status="degraded", reply_text="Chunk mode selection is not expected right now")

    selected_chunk_ids = list(job.selected_chunk_ids)
    if not selected_chunk_ids:
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=_chunk_mode_prompt(job, language=language),
            reply_markup=build_review_mode_keyboard(language=language),
            context="chunk_mode_missing_chunk_ids",
            job=job,
        )
        return PipelineResult(status="degraded" if not sent else "success", reply_text="Chunk selection missing")

    selected_chunks = [chunk for chunk in chunk_map.chunks if chunk.chunk_index in set(selected_chunk_ids)]

    if _is_back_to_menu(raw_text):
        reset_job = _reset_review_selection(job=job, updated_at=clock.now_iso())
        await task_repository.save_job(reset_job)
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=_chunk_mode_prompt(reset_job, language=language),
            reply_markup=build_review_mode_keyboard(language=language),
            context="chunk_mode_back_to_menu",
            job=reset_job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Chunk mode selection requested" if sent else "Chunk mode prompt failed",
        )

    selection_mode = _extract_supported_selection_mode(raw_text) or _normalize_selection_mode(job.selection_mode)
    selected_parcel_query = _extract_parcel_query(raw_text)
    if selected_parcel_query is None and selection_mode == "cadastral_parcel":
        selected_parcel_query = _extract_plain_parcel_query(raw_text)

    if selection_mode is None:
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=_chunk_mode_prompt(job, language=language),
            reply_markup=build_review_mode_keyboard(language=language),
            context="chunk_mode_prompt",
            job=job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Chunk mode selection requested" if sent else "Chunk mode prompt failed",
        )

    if selection_mode == "whole_chunk":
        total_selected_parcels = sum(len(chunk.parcel_ids) for chunk in selected_chunks)
        processing_job = job.model_copy(
            update={
                "status": "queued",
                "selection_mode": selection_mode,
                "selected_fragment_index": None,
                "selected_parcel_query": None,
                "selected_parcel_id": None,
                "selected_parcel_ids": [],
                "stage1_total_parcel_count": total_selected_parcels,
                "stage1_processed_parcel_count": 0,
                "stage1_current_batch_parcel_count": 0,
                "stage1_last_batch_parcel_count": 0,
                "stage1_last_batch_candidate_count": 0,
                "updated_at": clock.now_iso(),
            }
        )
        await task_repository.save_job(processing_job)
        start_sent, processing_job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=build_chunk_processing_started_message(processing_job, language=language),
            context="chunk_processing_started_message",
            job=processing_job,
        )

        async def _publish_batch_progress(updated_job: ProcessingJob) -> None:
            await task_repository.save_job(updated_job)
            if updated_job.batch_run_status == "failed":
                return
            if updated_job.completed_batches is None or updated_job.total_batches is None:
                return
            sent, _sent_job = await send_message_safely(
                messaging_channel=messaging_channel,
                task_repository=task_repository,
                clock=clock,
                chat_id=job.chat_id,
                text=build_chunk_batch_progress_message(updated_job, language=language),
                context="chunk_batch_progress_update",
                job=updated_job,
            )
            logger.info(
                "WHOLE_CHUNK_BATCH_PROGRESS_SENT",
                extra={
                    "job_id": updated_job.job_id,
                    "batch_index": updated_job.completed_batches,
                    "total_batches": updated_job.total_batches,
                    "status": updated_job.batch_run_status,
                    "sent": sent,
                },
            )

        completed_job, _updated_chunk_map = await run_selected_chunks(
            job=processing_job,
            region=selected_region,
            parcels=await parcel_provider.fetch_parcels(selected_region),
            selected_chunk_ids=selected_chunk_ids,
            region_chunk_map_repository=region_chunk_map_repository,
            chunk_map=chunk_map,
            imagery_provider=imagery_provider,
            image_annotator=image_annotator,
            object_storage=object_storage,
            vision_analyzer=vision_analyzer,
            scoring_settings_provider=scoring_settings_provider,
            result_export_settings_provider=result_export_settings_provider,
            result_exporter=result_exporter,
            task_repository=task_repository,
            progress_callback=_publish_batch_progress,
            now_iso=clock.now_iso(),
        )
        await task_repository.save_job(completed_job)
        final_sent, completed_job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=build_task_confirmed_message(completed_job, language=language),
            reply_markup=(
                build_failed_chunk_recovery_keyboard(language=language)
                if completed_job.status == "failed"
                else None
            ),
            context="chunk_processing_completed_message",
            job=completed_job,
        )
        if completed_job.status == "failed":
            if completed_job.failed_batch_index is not None:
                logger.info(
                    "WHOLE_CHUNK_RECOVERY_OPTIONS_SENT",
                    extra={
                        "job_id": completed_job.job_id,
                        "failed_batch_index": completed_job.failed_batch_index,
                        "sent": final_sent,
                    },
                )
            return PipelineResult(
                status="failed" if final_sent else "degraded",
                reply_text="Chunk processing failed" if final_sent else "Chunk processing failure delivery failed",
                error_type="deterministic_planner_failure",
            )
        return PipelineResult(
            status="success" if start_sent and final_sent else "degraded",
            reply_text="Chunk processing started" if start_sent else "Chunk processing delivery failed",
        )

    if len(selected_chunk_ids) != 1:
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=_single_chunk_required_prompt(language=language),
            context="single_chunk_required",
            job=job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Single chunk required for direct review" if sent else "Single chunk prompt failed",
        )

    selected_chunk = next(chunk for chunk in chunk_map.chunks if chunk.chunk_index == selected_chunk_ids[0])
    chunk_parcels = await _fetch_chunk_parcels(selected_region, parcel_provider, selected_chunk.parcel_ids)
    chunk_fragment = MapFragment(
        fragment_id=selected_chunk.chunk_id,
        region_id=selected_chunk.region_id,
        parcel_ids=selected_chunk.parcel_ids,
        analysis_parcel_ids=selected_chunk.parcel_ids,
        deferred_parcel_ids=[],
        bbox_min=selected_chunk.bbox_min,
        bbox_max=selected_chunk.bbox_max,
        target_width_px=1800,
        target_height_px=1200,
    )
    raw_chunk_frame = await fetch_fragment_frame(fragment=chunk_fragment, imagery_provider=imagery_provider)
    cadastre_preview_frame, cadastre_preview_link = await fetch_and_store_selected_chunk_cadastre_preview(
        job_id=job.job_id,
        fragment=chunk_fragment,
        chunk=selected_chunk,
        parcels=chunk_parcels,
        imagery_provider=imagery_provider,
        object_storage=object_storage,
        frame=raw_chunk_frame,
    )

    if selection_mode == "cadastral_parcel":
        target_parcels = _resolve_parcel_targets(chunk_parcels, selected_parcel_query)
        if not target_parcels:
            pending_parcel_job = job.model_copy(
                update={
                    "selection_mode": "cadastral_parcel",
                    "updated_at": clock.now_iso(),
                }
            )
            await task_repository.save_job(pending_parcel_job)
            sent, _job = await send_message_safely(
                messaging_channel=messaging_channel,
                task_repository=task_repository,
                clock=clock,
                chat_id=job.chat_id,
                text=_parcel_selection_prompt(language=language),
                reply_markup=build_return_only_keyboard(language=language),
                context="chunk_parcel_target_missing",
                job=pending_parcel_job,
            )
            return PipelineResult(status="success" if sent else "degraded", reply_text="Parcel target required")
        processing_job = job.model_copy(
            update={
                "status": "queued",
                "selection_mode": selection_mode,
                "selected_parcel_query": selected_parcel_query,
                "selected_parcel_id": target_parcels[0].parcel_id if len(target_parcels) == 1 else None,
                "selected_parcel_ids": [parcel.parcel_id for parcel in target_parcels],
                "selected_fragment_index": None,
                "source_image_link": cadastre_preview_link,
                "source_image_fragment_id": selected_chunk.chunk_id,
                "stage1_planning_image_link": None,
                "fragment_count": 0,
                "stage1_puzzle_fragment_count": 0,
                "updated_at": clock.now_iso(),
            }
        )
        await task_repository.save_job(processing_job)
        start_sent, processing_job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=build_chunk_processing_started_message(processing_job, language=language),
            context="chunk_processing_started_message",
            job=processing_job,
        )
        completed_job = await _run_chunk_parcel_reviews(
            processing_job=processing_job,
            region_name=selected_region.official_name,
            chunk_parcels=chunk_parcels,
            target_parcels=target_parcels,
            chunk_id=selected_chunk.chunk_id,
            cadastre_preview_link=cadastre_preview_link,
            imagery_provider=imagery_provider,
            image_annotator=image_annotator,
            object_storage=object_storage,
            vision_analyzer=vision_analyzer,
            scoring_settings_provider=scoring_settings_provider,
            result_export_settings_provider=result_export_settings_provider,
            result_exporter=result_exporter,
            now_iso=clock.now_iso(),
        )
        await task_repository.save_job(completed_job)
        final_sent, completed_job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=(
                direct_parcel_completed_message(
                    job=completed_job,
                    parcel=target_parcels[0],
                    region=selected_region,
                    language=language,
                )
                if len(target_parcels) == 1
                else build_task_confirmed_message(completed_job, language=language)
            ),
            reply_markup=build_review_mode_keyboard(language=language),
            context="chunk_processing_completed_message",
            job=completed_job,
        )
        if completed_job.status == "failed":
            return PipelineResult(
                status="failed" if final_sent else "degraded",
                reply_text="Parcel review failed" if final_sent else "Parcel review delivery failed",
            )
        followup_job = job.model_copy(
            update={
                "status": "awaiting_selection_mode",
                "selection_mode": "cadastral_parcel",
                "selected_parcel_query": None,
                "selected_parcel_id": None,
                "selected_parcel_ids": [],
                "source_image_link": cadastre_preview_link,
                "source_image_fragment_id": selected_chunk.chunk_id,
                "stage1_planning_image_link": None,
                "fragment_count": 0,
                "stage1_puzzle_fragment_count": 0,
                "updated_at": clock.now_iso(),
            }
        )
        await task_repository.save_job(followup_job)
        return PipelineResult(
            status="success" if start_sent and final_sent else "degraded",
            reply_text="Parcel review started" if start_sent else "Parcel review delivery failed",
        )

    return PipelineResult(status="degraded", reply_text="Unsupported selection mode")


async def _run_chunk_parcel_reviews(
    *,
    processing_job: ProcessingJob,
    region_name: str,
    chunk_parcels: list[CadastralParcel],
    target_parcels: list[CadastralParcel],
    chunk_id: str,
    cadastre_preview_link: str | None,
    imagery_provider: ImageryProviderPort,
    image_annotator: ImageAnnotationPort,
    object_storage: ObjectStoragePort,
    vision_analyzer: VisionAnalyzerPort,
    scoring_settings_provider: ScoringSettingsProviderPort,
    result_export_settings_provider: ResultExportSettingsProviderPort,
    result_exporter: ResultExporterPort,
    now_iso: str,
) -> ProcessingJob:
    """Run direct parcel review for one or more chunk-scoped lot/plan targets."""
    completed_count = 0
    exported_rows = 0
    aggregated_errors = list(processing_job.errors)
    last_source_image_link = cadastre_preview_link
    final_status = "completed"
    for target_parcel in target_parcels:
        fragment = build_candidate_review_fragment(
            region_id=chunk_id,
            target_parcel_id=target_parcel.parcel_id,
            parcels=chunk_parcels,
        )
        parcel_job = processing_job.model_copy(
            update={
                "selected_parcel_id": target_parcel.parcel_id,
                "source_image_link": cadastre_preview_link,
                "source_image_fragment_id": fragment.fragment_id,
                "updated_at": now_iso,
            }
        )
        reviewed_job = await run_direct_stage2_review_pipeline(
            job=parcel_job,
            region_name=region_name,
            parcels=chunk_parcels,
            review_fragment=fragment,
            imagery_provider=imagery_provider,
            image_annotator=image_annotator,
            object_storage=object_storage,
            vision_analyzer=vision_analyzer,
            scoring_settings_provider=scoring_settings_provider,
            result_export_settings_provider=result_export_settings_provider,
            result_exporter=result_exporter,
            source_image_link=cadastre_preview_link,
            source_image_fragment_id=fragment.fragment_id,
            planner_image_link=None,
            selection_mode="cadastral_parcel",
            now_iso=now_iso,
        )
        if reviewed_job.errors:
            aggregated_errors.extend(reviewed_job.errors)
        last_source_image_link = reviewed_job.source_image_link or last_source_image_link
        if reviewed_job.status == "completed":
            completed_count += 1
            exported_rows += reviewed_job.preview_result_row_count or 0
            continue
        final_status = "partial" if completed_count > 0 else "failed"
    if completed_count == len(target_parcels):
        final_status = "completed"
    return processing_job.model_copy(
        update={
            "status": final_status,
            "selected_parcel_id": target_parcels[0].parcel_id if len(target_parcels) == 1 else None,
            "selected_parcel_ids": [parcel.parcel_id for parcel in target_parcels],
            "source_image_link": last_source_image_link,
            "source_image_fragment_id": chunk_id,
            "stage2_review_count": completed_count,
            "preview_result_row_count": exported_rows,
            "results_sheet_exported": exported_rows > 0,
            "errors": aggregated_errors,
            "updated_at": now_iso,
        }
    )


async def retry_failed_chunk_batch(
    *,
    job: ProcessingJob,
    region_resolver: RegionResolverPort,
    parcel_provider: ParcelProviderPort,
    region_chunk_map_repository: RegionChunkMapRepositoryPort,
    imagery_provider: ImageryProviderPort,
    image_annotator: ImageAnnotationPort,
    object_storage: ObjectStoragePort,
    vision_analyzer: VisionAnalyzerPort,
    scoring_settings_provider: ScoringSettingsProviderPort,
    result_export_settings_provider: ResultExportSettingsProviderPort,
    result_exporter: ResultExporterPort,
    task_repository: TaskStateRepositoryPort,
    messaging_channel: MessagingChannelPort,
    clock: ClockPort,
    language: str = "ru",
) -> PipelineResult:
    """Resume a failed whole-chunk job from its saved batch checkpoint."""
    if job.failed_batch_index is None or not job.selected_chunk_ids or job.selection_mode != "whole_chunk":
        return PipelineResult(status="degraded", reply_text="No failed whole-chunk batch is available for retry")
    logger.info(
        "WHOLE_CHUNK_RETRY_BATCH_STARTED",
        extra={"job_id": job.job_id, "failed_batch_index": job.failed_batch_index},
    )
    selected_region = await _resolve_job_region(job, region_resolver)
    if selected_region is None:
        return PipelineResult(status="failed", reply_text="Selected region could not be resolved")
    chunk_map = await region_chunk_map_repository.get_chunk_map(selected_region.region_id)
    if chunk_map is None:
        return PipelineResult(status="failed", reply_text="Chunk map is missing for the selected region")
    retry_job = job.model_copy(
        update={
            "status": "queued",
            "errors": [],
            "updated_at": clock.now_iso(),
        }
    )
    await task_repository.save_job(retry_job)
    start_sent, retry_job = await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=job.chat_id,
        text=_retry_failed_batch_started_message(retry_job, language=language),
        context="chunk_retry_started_message",
        job=retry_job,
    )
    completed_job, _updated_chunk_map = await run_selected_chunks(
        job=retry_job,
        region=selected_region,
        parcels=await parcel_provider.fetch_parcels(selected_region),
        selected_chunk_ids=list(retry_job.selected_chunk_ids),
        region_chunk_map_repository=region_chunk_map_repository,
        chunk_map=chunk_map,
        imagery_provider=imagery_provider,
        image_annotator=image_annotator,
        object_storage=object_storage,
        vision_analyzer=vision_analyzer,
        scoring_settings_provider=scoring_settings_provider,
        result_export_settings_provider=result_export_settings_provider,
        result_exporter=result_exporter,
        task_repository=task_repository,
        resume_failed_batch=True,
        now_iso=clock.now_iso(),
    )
    await task_repository.save_job(completed_job)
    final_sent, completed_job = await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=job.chat_id,
        text=build_task_confirmed_message(completed_job, language=language),
        context="chunk_retry_completed_message",
        job=completed_job,
    )
    if completed_job.status == "failed":
        return PipelineResult(
            status="failed" if final_sent else "degraded",
            reply_text="Chunk batch retry failed" if final_sent else "Chunk batch retry delivery failed",
        )
    return PipelineResult(
        status="success" if start_sent and final_sent else "degraded",
        reply_text="Chunk batch retry started" if start_sent else "Chunk batch retry delivery failed",
    )


async def restart_whole_chunk_processing(
    *,
    job: ProcessingJob,
    region_resolver: RegionResolverPort,
    parcel_provider: ParcelProviderPort,
    region_chunk_map_repository: RegionChunkMapRepositoryPort,
    imagery_provider: ImageryProviderPort,
    image_annotator: ImageAnnotationPort,
    object_storage: ObjectStoragePort,
    vision_analyzer: VisionAnalyzerPort,
    scoring_settings_provider: ScoringSettingsProviderPort,
    result_export_settings_provider: ResultExportSettingsProviderPort,
    result_exporter: ResultExporterPort,
    task_repository: TaskStateRepositoryPort,
    messaging_channel: MessagingChannelPort,
    clock: ClockPort,
    language: str = "ru",
) -> PipelineResult:
    """Restart whole-chunk processing from batch one."""
    if not job.selected_chunk_ids or job.selection_mode != "whole_chunk":
        return PipelineResult(status="degraded", reply_text="No whole-chunk selection is available for restart")
    logger.info(
        "WHOLE_CHUNK_RESTART_STARTED",
        extra={"job_id": job.job_id, "selected_chunk_ids": list(job.selected_chunk_ids)},
    )
    selected_region = await _resolve_job_region(job, region_resolver)
    if selected_region is None:
        return PipelineResult(status="failed", reply_text="Selected region could not be resolved")
    chunk_map = await region_chunk_map_repository.get_chunk_map(selected_region.region_id)
    if chunk_map is None:
        return PipelineResult(status="failed", reply_text="Chunk map is missing for the selected region")
    restart_job = job.model_copy(
        update={
            "status": "queued",
            "errors": [],
            "failed_batch_index": None,
            "completed_batches": 0,
            "current_batch_index": 1,
            "last_completed_batch_index": 0,
            "last_completed_fragment_index": 0,
            "batch_run_status": "stage1_running",
            "updated_at": clock.now_iso(),
        }
    )
    await task_repository.save_job(restart_job)
    start_sent, restart_job = await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=job.chat_id,
        text=_restart_whole_chunk_started_message(restart_job, language=language),
        context="chunk_restart_started_message",
        job=restart_job,
    )
    completed_job, _updated_chunk_map = await run_selected_chunks(
        job=restart_job,
        region=selected_region,
        parcels=await parcel_provider.fetch_parcels(selected_region),
        selected_chunk_ids=list(restart_job.selected_chunk_ids),
        region_chunk_map_repository=region_chunk_map_repository,
        chunk_map=chunk_map,
        imagery_provider=imagery_provider,
        image_annotator=image_annotator,
        object_storage=object_storage,
        vision_analyzer=vision_analyzer,
        scoring_settings_provider=scoring_settings_provider,
        result_export_settings_provider=result_export_settings_provider,
        result_exporter=result_exporter,
        task_repository=task_repository,
        resume_failed_batch=False,
        now_iso=clock.now_iso(),
    )
    await task_repository.save_job(completed_job)
    final_sent, completed_job = await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=job.chat_id,
        text=build_task_confirmed_message(completed_job, language=language),
        reply_markup=(
            build_failed_chunk_recovery_keyboard(language=language)
            if completed_job.status == "failed"
            else None
        ),
        context="chunk_restart_completed_message",
        job=completed_job,
    )
    if completed_job.status == "failed":
        return PipelineResult(
            status="failed" if final_sent else "degraded",
            reply_text="Chunk restart failed" if final_sent else "Chunk restart delivery failed",
        )
    return PipelineResult(
        status="success" if start_sent and final_sent else "degraded",
        reply_text="Chunk restart started" if start_sent else "Chunk restart delivery failed",
    )


async def _resolve_job_region(
    job: ProcessingJob,
    region_resolver: RegionResolverPort,
) -> OfficialRegion | None:
    """Reload the official region for the current job."""
    if not job.selected_region_name:
        return None
    regions = await region_resolver.resolve(job.selected_region_name)
    if job.selected_region_id:
        for region in regions:
            if region.region_id == job.selected_region_id:
                return region
    return regions[0] if regions else None


def _extract_chunk_ids(raw_text: str) -> list[int]:
    normalized = " ".join(str(raw_text or "").strip().split())
    if not normalized:
        return []
    if re.fullmatch(r"\d+(?:\s*,\s*\d+)*", normalized):
        return [int(value) for value in re.findall(r"\d+", normalized) if int(value) > 0]
    if not re.search(r"\bchunk(?:s)?\b|чанк(?:и|а|ов)?\b", normalized, flags=re.IGNORECASE):
        return []
    return [int(value) for value in re.findall(r"\d+", normalized) if int(value) > 0]


def _normalize_selection_mode(value: str | None) -> str | None:
    normalized = str(value or "").strip().lower()
    return normalized if normalized in {"whole_chunk", "cadastral_parcel"} else None


def _extract_selection_mode(raw_text: str) -> str | None:
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    if not normalized:
        return None
    if normalized in {"check whole chunk", "проверить весь чанк", "весь чанк"}:
        return "whole_chunk"
    if normalized in {"fragment", "фрагмент"}:
        return "ai_fragment"
    if normalized in {"cadastral address", "кадастровый адрес"}:
        return "cadastral_parcel"
    if re.search(r"\b(check\s*whole\s*chunk|whole\s*chunk|full\s*chunk)\b", normalized):
        return "whole_chunk"
    if re.search(r"\b(ai\s*fragment|fragment|puzzle)\b", normalized):
        return "ai_fragment"
    if re.search(r"\b(parcel|address|lot\s*plan|lot/plan|lot_plan|lotplan|cadastre)\b", normalized):
        return "cadastral_parcel"
    if "лот план" in normalized or "адрес" in normalized or "участок" in normalized or "кадастр" in normalized:
        return "cadastral_parcel"
    return None
def _extract_supported_selection_mode(raw_text: str) -> str | None:
    """Return only review modes that are still supported by the current UX."""
    normalized = _extract_selection_mode(raw_text)
    return normalized if normalized in {"whole_chunk", "cadastral_parcel"} else None


def _extract_fragment_index(raw_text: str) -> int | None:
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    if not re.search(r"\b(fragment|фрагмент|ai\s*fragment|puzzle)\b", normalized):
        return None
    matches = [int(value) for value in re.findall(r"\b\d+\b", normalized) if int(value) > 0]
    return matches[0] if matches else None


def _extract_parcel_query(raw_text: str) -> str | None:
    normalized = " ".join(str(raw_text or "").strip().split())
    lowered = normalized.lower()
    for keyword in ("parcel", "address", "lot plan", "lot/plan", "lot_plan", "lotplan", "участок", "адрес", "лот план", "cadastre", "кадастр"):
        index = lowered.find(keyword)
        if index >= 0:
            tail = normalized[index + len(keyword) :].strip(" ,:-")
            return tail or None
    return None


def _extract_plain_positive_int(raw_text: str) -> int | None:
    """Return a standalone positive integer from plain text like '3'."""
    normalized = " ".join(str(raw_text or "").strip().split())
    if not re.fullmatch(r"\d+", normalized):
        return None
    value = int(normalized)
    return value if value > 0 else None


def _extract_plain_parcel_query(raw_text: str) -> str | None:
    """Return free-form parcel input after the user has already chosen parcel mode."""
    normalized = " ".join(str(raw_text or "").strip().split())
    if not normalized:
        return None
    if _is_back_to_menu(normalized):
        return None
    if _extract_selection_mode(normalized) is not None:
        return None
    return normalized


async def _fetch_chunk_parcels(
    region: OfficialRegion,
    parcel_provider: ParcelProviderPort,
    chunk_parcel_ids: list[str],
) -> list[CadastralParcel]:
    parcels = await parcel_provider.fetch_parcels(region)
    parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
    return [parcels_by_id[parcel_id] for parcel_id in chunk_parcel_ids if parcel_id in parcels_by_id]


def _resolve_parcel_targets(parcels: list[CadastralParcel], query: str | None) -> list[CadastralParcel]:
    if not query:
        return []
    ordered = sort_stage1_batch_parcels(parcels)
    ordinal_lookup = {str(index): parcel for index, parcel in enumerate(ordered, start=1)}
    resolved: list[CadastralParcel] = []
    seen_ids: set[str] = set()
    for token in _tokenize_parcel_query(query):
        matches = _resolve_parcel_token(parcels=parcels, token=token, ordinal_lookup=ordinal_lookup)
        for parcel in matches:
            if parcel.parcel_id in seen_ids:
                continue
            seen_ids.add(parcel.parcel_id)
            resolved.append(parcel)
    return resolved


def _normalize_parcel_query(query: str) -> str:
    """Normalize parcel selection text so prompts like 'parcel 123' resolve correctly."""
    normalized_query = " ".join(str(query).strip().split()).lower()
    for prefix in ("parcel ", "parcel: ", "address ", "address: ", "lot plan ", "lot plan: ", "lot/plan ", "lot/plan: ", "lot_plan ", "lot_plan: ", "lotplan ", "lotplan: ", "лот план ", "лот план: "):
        if normalized_query.startswith(prefix):
            candidate = normalized_query[len(prefix):].strip()
            if candidate:
                return candidate
    return normalized_query


def _tokenize_parcel_query(query: str) -> list[str]:
    """Split multi-parcel input while preserving single free-form addresses."""
    normalized = " ".join(str(query or "").strip().split())
    if not normalized:
        return []
    if ";" in normalized or "\n" in normalized:
        return [token.strip() for token in re.split(r"[;\n]+", normalized) if token.strip()]
    if "," in normalized:
        comma_tokens = [token.strip() for token in normalized.split(",") if token.strip()]
        if len(comma_tokens) > 1 and all(_looks_like_compact_parcel_token(token) for token in comma_tokens):
            return comma_tokens
    return [normalized]


def _looks_like_compact_parcel_token(token: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9/_-]+(?:\s*[A-Za-z0-9/_-]+)?", token.strip()))


def _resolve_parcel_token(
    *,
    parcels: list[CadastralParcel],
    token: str,
    ordinal_lookup: dict[str, CadastralParcel],
) -> list[CadastralParcel]:
    normalized_token = _normalize_parcel_query(token)
    range_match = re.fullmatch(r"(\d+)\s*-\s*(\d+)", normalized_token)
    if range_match:
        start = int(range_match.group(1))
        end = int(range_match.group(2))
        if start > 0 and end >= start:
            return [ordinal_lookup[str(index)] for index in range(start, end + 1) if str(index) in ordinal_lookup]
    direct_matches = _match_parcels_by_text(parcels=parcels, normalized_query=normalized_token)
    if direct_matches:
        return direct_matches
    ordinal_match = ordinal_lookup.get(normalized_token)
    return [ordinal_match] if ordinal_match is not None else []


def _match_parcels_by_text(*, parcels: list[CadastralParcel], normalized_query: str) -> list[CadastralParcel]:
    matches: list[CadastralParcel] = []
    for parcel in parcels:
        parcel_id = str(parcel.parcel_id).strip().lower()
        address_text = str(parcel.address_text or "").strip().lower()
        lot_plan = str(parcel.lot_plan or "").strip().lower()
        if normalized_query == parcel_id:
            matches.append(parcel)
            continue
        if normalized_query == address_text or (address_text and normalized_query in address_text):
            matches.append(parcel)
            continue
        if normalized_query == lot_plan or (lot_plan and normalized_query in lot_plan):
            matches.append(parcel)
    return matches


def _is_back_to_menu(raw_text: str) -> bool:
    """Return True when the user wants to abandon the current review-mode branch."""
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    return normalized in {"возврат", "назад", "back"}


def is_failed_chunk_retry_text(raw_text: str) -> bool:
    """Return True when the user asks to retry the failed whole-chunk batch."""
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    return normalized in {
        "retry batch",
        "resume batch",
        "retry failed batch",
        "повторить батч",
        "повторить проблемный батч",
        "возобновить батч",
    }


def is_whole_chunk_restart_text(raw_text: str) -> bool:
    """Return True when the user asks to restart whole-chunk processing from the beginning."""
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    return normalized in {
        "restart chunk",
        "restart whole chunk",
        "перезапустить chunk",
        "перезапустить чанк",
        "запустить chunk заново",
        "запустить чанк заново",
    }


def _reset_review_selection(*, job: ProcessingJob, updated_at: str) -> ProcessingJob:
    """Reset mode-specific input so the user can start the selection again."""
    return job.model_copy(
        update={
            "status": "awaiting_selection_mode",
            "selection_mode": None,
            "selected_fragment_index": None,
            "selected_parcel_query": None,
            "selected_parcel_id": None,
            "selected_parcel_ids": [],
            "updated_at": updated_at,
        }
    )


def _chunk_selection_prompt(*, language: str) -> str:
    if language == "en":
        return "Write the chunk number, for example: 15."
    return (
        "Напишите номер чанка, например: 15."
    )


def _single_chunk_required_prompt(*, language: str) -> str:
    if language == "en":
        return "Lot/plan review requires exactly one selected chunk."
    return "Проверка lot/plan требует ровно один выбранный чанк."


async def _prepare_selected_chunk_review_previews(
    *,
    job: ProcessingJob,
    selected_region: OfficialRegion,
    selected_chunk: RegionChunk,
    parcel_provider: ParcelProviderPort,
    imagery_provider: ImageryProviderPort,
    object_storage: ObjectStoragePort,
    result_exporter: ResultExporterPort,
    now_iso: str,
) -> ProcessingJob:
    """Precompute the selected chunk cadastral preview before mode selection."""
    chunk_parcels = await _fetch_chunk_parcels(selected_region, parcel_provider, selected_chunk.parcel_ids)
    chunk_fragment = MapFragment(
        fragment_id=selected_chunk.chunk_id,
        region_id=selected_chunk.region_id,
        parcel_ids=selected_chunk.parcel_ids,
        analysis_parcel_ids=selected_chunk.parcel_ids,
        deferred_parcel_ids=[],
        bbox_min=selected_chunk.bbox_min,
        bbox_max=selected_chunk.bbox_max,
        target_width_px=1800,
        target_height_px=1200,
    )
    raw_chunk_frame = await fetch_fragment_frame(fragment=chunk_fragment, imagery_provider=imagery_provider)
    _cadastre_preview_frame, cadastre_preview_link = await fetch_and_store_selected_chunk_cadastre_preview(
        job_id=job.job_id,
        fragment=chunk_fragment,
        chunk=selected_chunk,
        parcels=chunk_parcels,
        imagery_provider=imagery_provider,
        object_storage=object_storage,
        frame=raw_chunk_frame,
    )
    await result_exporter.append_or_update_selected_chunk_lot_plan_rows(
        build_selected_chunk_lot_plan_rows(
            job_id=job.job_id,
            region_name=selected_region.official_name,
            chunk_id=selected_chunk.chunk_id,
            chunk_index=selected_chunk.chunk_index,
            parcels=chunk_parcels,
            drive_image_link=cadastre_preview_link,
        )
    )
    stage1_fragments = build_stage1_fragments(
        scope_id=selected_chunk.chunk_id,
        parcels=chunk_parcels,
        job_id=job.job_id,
        chunk_id=selected_chunk.chunk_id,
    )
    return job.model_copy(
        update={
            "source_image_link": cadastre_preview_link,
            "source_image_fragment_id": selected_chunk.chunk_id,
            "stage1_planning_image_link": None,
            "fragment_count": len(stage1_fragments),
            "stage1_puzzle_fragment_count": len(stage1_fragments),
            "updated_at": now_iso,
        }
    )


def _fragment_selection_prompt(*, language: str) -> str:
    """Prompt for a concrete AI fragment number within the selected chunk."""
    if language == "en":
        return "Specify the AI fragment number, for example: fragment 1. Use Back to return to the review menu."
    return "Укажите номер AI-фрагмента, например: фрагмент 1. Нажмите «Возврат», чтобы вернуться в меню."


def _parcel_selection_prompt(*, language: str) -> str:
    """Prompt for the parcel lot/plan or address within the selected chunk."""
    if language == "en":
        return (
            "Enter one or more lot/plan values or addresses, for example: 1RP100001, 2RP100001 or 12 Riverwalk Drive. "
            "Use Back to return to the review menu."
        )
    return (
        "Введите один или несколько lot/plan или адресов в выбранном чанке, "
        "например: 1RP100001, 2RP100001 или 12 Riverwalk Drive. "
        "Нажмите «Возврат», чтобы вернуться в меню."
    )


def _chunk_mode_prompt(job: ProcessingJob, *, language: str) -> str:
    """Prompt the user to choose how the selected chunk should be reviewed."""
    chunk_text = ", ".join(str(item) for item in job.selected_chunk_ids) or "-"
    if language == "en":
        return "\n".join([
            "Chunk selected.",
            f"Job ID: {job.job_id}",
            f"Region: {job.selected_region_name}",
            f"Chunks: {chunk_text}",
            "Choose a review mode:",
            "1. Check whole chunk - run Stage 1 screening for the entire selected chunk.",
            "2. Check lot/plan - skip whole-chunk screening and review one or more specific lot/plans or addresses in this chunk.",
            "Use the buttons below or reply with check whole chunk / check lot/plan.",
        ])
    return "\n".join([
        "Чанк выбран.",
        f"Job ID: {job.job_id}",
        f"Район: {job.selected_region_name}",
        f"Чанки: {chunk_text}",
        "Выберите режим проверки:",
        "1. Проверить весь чанк - запустить общий screening всего выбранного чанка.",
        "2. Проверить lot/plan - пропустить общий screening чанка и проверить один или несколько выбранных lot/plan или адресов в этом чанке.",
        "Используйте кнопки ниже или ответьте: проверить весь чанк / проверить lot/plan.",
    ])
def _retry_failed_batch_started_message(job: ProcessingJob, *, language: str) -> str:
    chunk_text = ", ".join(str(item) for item in job.selected_chunk_ids) or "-"
    if language == "en":
        return f"Retrying failed batch {job.failed_batch_index or '-'} for chunk {chunk_text}."
    return f"Повторяю проблемный батч {job.failed_batch_index or '-'} для чанка {chunk_text}."


def _restart_whole_chunk_started_message(job: ProcessingJob, *, language: str) -> str:
    chunk_text = ", ".join(str(item) for item in job.selected_chunk_ids) or "-"
    if language == "en":
        return f"Restarting whole-chunk processing from batch 1 for chunk {chunk_text}."
    return f"Перезапускаю обработку чанка {chunk_text} с батча 1."

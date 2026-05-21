"""Chunk selection mode flow for whole chunk, AI fragment, or parcel review."""
from __future__ import annotations

import logging
import re

from src.domain.contracts.geo_ports import (
    ClockPort,
    GeoIntakeAgentPort,
    GeoSpatialPlanningAgentPort,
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
from src.domain.geo import CadastralParcel, Coordinate, GeoIntakeInterpretation, MapFragment, OfficialRegion, RegionChunk
from src.domain.jobs import ProcessingJob
from src.domain.pipeline_status import PipelineResult
from src.services.geo_processing.chunk_flow import run_selected_chunks
from src.services.geo_processing.direct_review_pipeline import run_direct_stage2_review_pipeline
from src.services.geo_processing.spatial_planning import plan_chunk_puzzle_fragments
from src.use_cases.fragment_processing import build_candidate_review_fragment
from src.use_cases.imagery import (
    fetch_and_store_selected_chunk_cadastre_preview,
    fetch_and_store_selected_chunk_planned_fragments_preview,
    fetch_fragment_frame,
)
from src.services.geo_processing.messaging import send_message_safely
from src.use_cases.task_status import (
    build_chunk_cadastre_image_message,
    build_chunk_processing_started_message,
    build_failed_chunk_recovery_keyboard,
    build_return_only_keyboard,
    build_stage1_planning_image_message,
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
    spatial_planning_agent: GeoSpatialPlanningAgentPort,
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

    intake = await geo_intake_agent.interpret(raw_text)

    if job.status == "awaiting_chunk_selection":
        chunk_ids = _extract_chunk_ids(intake, raw_text)
        if not chunk_ids:
            sent, _job = await send_message_safely(
                messaging_channel=messaging_channel,
                task_repository=task_repository,
                clock=clock,
                chat_id=job.chat_id,
                text=_chunk_selection_prompt(language=language),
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
                spatial_planning_agent=spatial_planning_agent,
                now_iso=clock.now_iso(),
            )
        await task_repository.save_job(pending_job)

        if intake.selection_mode is None:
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
            if len(selected_chunks) == 1 and pending_job.stage1_planning_image_link:
                await send_message_safely(
                    messaging_channel=messaging_channel,
                    task_repository=task_repository,
                    clock=clock,
                    chat_id=job.chat_id,
                    text=build_stage1_planning_image_message(pending_job, language=language),
                    context="chunk_fragment_preview_ready",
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

        job = pending_job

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

    selection_mode = (
        _normalize_selection_mode(intake.selection_mode)
        or _extract_selection_mode(raw_text)
        or _normalize_selection_mode(job.selection_mode)
    )
    selected_fragment_index = intake.selected_fragment_index or _extract_fragment_index(raw_text)
    selected_parcel_query = intake.selected_parcel_query or _extract_parcel_query(raw_text)
    if selected_fragment_index is None and selection_mode == "ai_fragment":
        selected_fragment_index = _extract_plain_positive_int(raw_text)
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
        processing_job = job.model_copy(
            update={
                "status": "queued",
                "selection_mode": selection_mode,
                "selected_fragment_index": None,
                "selected_parcel_query": None,
                "selected_parcel_id": None,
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
            spatial_planning_agent=spatial_planning_agent,
            task_repository=task_repository,
            now_iso=clock.now_iso(),
        )
        await task_repository.save_job(completed_job)
        if completed_job.stage1_planning_image_link:
            preview_job = completed_job.model_copy(
                update={
                    "stage1_puzzle_fragment_count": completed_job.stage1_puzzle_fragment_count
                    or completed_job.fragment_count
                    or 0,
                }
            )
            await send_message_safely(
                messaging_channel=messaging_channel,
                task_repository=task_repository,
                clock=clock,
                chat_id=job.chat_id,
                text=build_stage1_planning_image_message(preview_job, language=language),
                context="stage1_planning_image_ready",
                job=preview_job,
            )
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

    if selection_mode == "ai_fragment":
        if selected_fragment_index is None:
            pending_fragment_job = job.model_copy(
                update={
                    "selection_mode": "ai_fragment",
                    "updated_at": clock.now_iso(),
                }
            )
            await task_repository.save_job(pending_fragment_job)
            sent, _job = await send_message_safely(
                messaging_channel=messaging_channel,
                task_repository=task_repository,
                clock=clock,
                chat_id=job.chat_id,
                text=_fragment_selection_prompt(language=language),
                reply_markup=build_return_only_keyboard(language=language),
                context="chunk_fragment_index_missing",
                job=pending_fragment_job,
            )
            return PipelineResult(status="success" if sent else "degraded", reply_text="Fragment index required")

        stage1_fragments = await plan_chunk_puzzle_fragments(
            scope_id=selected_chunk.chunk_id,
            chunk_id=selected_chunk.chunk_id,
            region_name=selected_region.official_name,
            parcels=chunk_parcels,
            imagery_provider=imagery_provider,
            planning_agent=spatial_planning_agent,
            planning_image_bytes=cadastre_preview_frame.image_bytes,
            job_id=job.job_id,
        )
        if not stage1_fragments:
            return PipelineResult(status="failed", reply_text="AI planner returned no fragments")
        if selected_fragment_index > len(stage1_fragments):
            sent, _job = await send_message_safely(
                messaging_channel=messaging_channel,
                task_repository=task_repository,
                clock=clock,
                chat_id=job.chat_id,
                text=f"Fragment {selected_fragment_index} is out of range. Available fragments: {len(stage1_fragments)}",
                context="chunk_fragment_index_out_of_range",
                job=job,
            )
            return PipelineResult(status="success" if sent else "degraded", reply_text="Fragment index out of range")

        selected_fragment = stage1_fragments[selected_fragment_index - 1]
        planned_fragments_link = None
        _planned_frame, planned_fragments_link = await fetch_and_store_selected_chunk_planned_fragments_preview(
            job_id=job.job_id,
            fragment=chunk_fragment,
            chunk=selected_chunk,
            fragments=stage1_fragments,
            imagery_provider=imagery_provider,
            object_storage=object_storage,
            frame=cadastre_preview_frame,
        )
        preview_job = job.model_copy(
            update={
                "stage1_planning_image_link": planned_fragments_link,
                "stage1_puzzle_fragment_count": len(stage1_fragments),
            }
        )
        await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=build_stage1_planning_image_message(preview_job, language=language),
            context="stage1_planning_image_ready",
            job=preview_job,
        )
        processing_job = job.model_copy(
            update={
                "status": "queued",
                "selection_mode": selection_mode,
                "selected_fragment_index": selected_fragment_index,
                "selected_parcel_query": None,
                "selected_parcel_id": None,
                "source_image_link": cadastre_preview_link,
                "source_image_fragment_id": selected_chunk.chunk_id,
                "stage1_planning_image_link": planned_fragments_link,
                "fragment_count": len(stage1_fragments),
                "stage1_puzzle_fragment_count": len(stage1_fragments),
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
        completed_job = await run_direct_stage2_review_pipeline(
            job=processing_job,
            region_name=selected_region.official_name,
            parcels=chunk_parcels,
            review_fragment=selected_fragment,
            imagery_provider=imagery_provider,
            image_annotator=image_annotator,
            object_storage=object_storage,
            vision_analyzer=vision_analyzer,
            scoring_settings_provider=scoring_settings_provider,
            result_export_settings_provider=result_export_settings_provider,
            result_exporter=result_exporter,
            source_image_link=cadastre_preview_link,
            source_image_fragment_id=selected_chunk.chunk_id,
            planner_image_link=planned_fragments_link,
            selection_mode=selection_mode,
            now_iso=clock.now_iso(),
        )
        await task_repository.save_job(completed_job)
        final_sent, completed_job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=build_task_confirmed_message(completed_job, language=language),
            context="chunk_processing_completed_message",
            job=completed_job,
        )
        if completed_job.status == "failed":
            return PipelineResult(
                status="failed" if final_sent else "degraded",
                reply_text="AI fragment review failed" if final_sent else "AI fragment review delivery failed",
            )
        return PipelineResult(
            status="success" if start_sent and final_sent else "degraded",
            reply_text="AI fragment review started" if start_sent else "AI fragment review delivery failed",
        )

    if selection_mode == "cadastral_parcel":
        target_parcel = _resolve_parcel_target(chunk_parcels, selected_parcel_query)
        if target_parcel is None:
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

        fragment = build_candidate_review_fragment(
            region_id=selected_chunk.chunk_id,
            target_parcel_id=target_parcel.parcel_id,
            parcels=chunk_parcels,
        )
        processing_job = job.model_copy(
            update={
                "status": "queued",
                "selection_mode": selection_mode,
                "selected_parcel_query": selected_parcel_query,
                "selected_parcel_id": target_parcel.parcel_id,
                "selected_fragment_index": None,
                "source_image_link": cadastre_preview_link,
                "source_image_fragment_id": fragment.fragment_id,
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
        completed_job = await run_direct_stage2_review_pipeline(
            job=processing_job,
            region_name=selected_region.official_name,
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
            selection_mode=selection_mode,
            now_iso=clock.now_iso(),
        )
        await task_repository.save_job(completed_job)
        final_sent, completed_job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=build_task_confirmed_message(completed_job, language=language),
            context="chunk_processing_completed_message",
            job=completed_job,
        )
        if completed_job.status == "failed":
            return PipelineResult(
                status="failed" if final_sent else "degraded",
                reply_text="Parcel review failed" if final_sent else "Parcel review delivery failed",
            )
        return PipelineResult(
            status="success" if start_sent and final_sent else "degraded",
            reply_text="Parcel review started" if start_sent else "Parcel review delivery failed",
        )

    return PipelineResult(status="degraded", reply_text="Unsupported selection mode")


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
    spatial_planning_agent: GeoSpatialPlanningAgentPort,
    task_repository: TaskStateRepositoryPort,
    messaging_channel: MessagingChannelPort,
    clock: ClockPort,
    language: str = "ru",
) -> PipelineResult:
    """Resume a failed whole-chunk job from its saved batch checkpoint."""
    if job.failed_batch_index is None or not job.selected_chunk_ids or job.selection_mode != "whole_chunk":
        return PipelineResult(status="degraded", reply_text="No failed whole-chunk batch is available for retry")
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
        spatial_planning_agent=spatial_planning_agent,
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
    spatial_planning_agent: GeoSpatialPlanningAgentPort,
    task_repository: TaskStateRepositoryPort,
    messaging_channel: MessagingChannelPort,
    clock: ClockPort,
    language: str = "ru",
) -> PipelineResult:
    """Restart whole-chunk processing from batch one."""
    if not job.selected_chunk_ids or job.selection_mode != "whole_chunk":
        return PipelineResult(status="degraded", reply_text="No whole-chunk selection is available for restart")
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
        spatial_planning_agent=spatial_planning_agent,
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


def _extract_chunk_ids(intake: GeoIntakeInterpretation, raw_text: str) -> list[int]:
    if intake.chunk_ids:
        return sorted({chunk_id for chunk_id in intake.chunk_ids if chunk_id > 0})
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
    return normalized if normalized in {"whole_chunk", "ai_fragment", "cadastral_parcel"} else None


def _extract_selection_mode(raw_text: str) -> str | None:
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    if not normalized:
        return None
    if normalized in {"область", "area"}:
        return "whole_chunk"
    if normalized in {"фрагмент", "fragment"}:
        return "ai_fragment"
    if normalized in {"кадастровый адрес", "cadastral address"}:
        return "cadastral_parcel"
    if re.search(r"\b(whole\s*chunk|full\s*chunk|весь\s*чанк|полный\s*чанк)\b", normalized):
        return "whole_chunk"
    if re.search(r"\b(ai\s*fragment|fragment|фрагмент(?:ы|а)?|puzzle)\b", normalized):
        return "ai_fragment"
    if re.search(r"\b(parcel|address|lot\s*plan|lot/plan|lot_plan|lotplan|участок|адрес|лот\s*план|cadastre|кадастр)\b", normalized):
        return "cadastral_parcel"
    return None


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


def _resolve_parcel_target(parcels: list[CadastralParcel], query: str | None) -> CadastralParcel | None:
    if not query:
        return None
    normalized_query = _normalize_parcel_query(query)
    for parcel in parcels:
        parcel_id = str(parcel.parcel_id).strip().lower()
        address_text = str(parcel.address_text or "").strip().lower()
        lot_plan = str(parcel.lot_plan or "").strip().lower()
        if normalized_query == parcel_id:
            return parcel
        if normalized_query == address_text or (address_text and normalized_query in address_text):
            return parcel
        if normalized_query == lot_plan or (lot_plan and normalized_query in lot_plan):
            return parcel
    return None


def _normalize_parcel_query(query: str) -> str:
    """Normalize parcel selection text so prompts like 'parcel 123' resolve correctly."""
    normalized_query = " ".join(str(query).strip().split()).lower()
    for prefix in ("parcel ", "parcel: ", "address ", "address: ", "lot plan ", "lot plan: ", "lot/plan ", "lot/plan: ", "lot_plan ", "lot_plan: ", "lotplan ", "lotplan: ", "лот план ", "лот план: "):
        if normalized_query.startswith(prefix):
            candidate = normalized_query[len(prefix):].strip()
            if candidate:
                return candidate
    return normalized_query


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
            "updated_at": updated_at,
        }
    )


def _chunk_selection_prompt(*, language: str) -> str:
    if language == "en":
        return (
            "Send the chunk number first, then choose how to review it:\n"
            "whole chunk, AI fragment, or parcel/address."
        )
    return (
        "Сначала отправьте номер чанка, затем выберите режим проверки:\n"
        "whole chunk, AI fragment или parcel/address."
    )


def _single_chunk_required_prompt(*, language: str) -> str:
    if language == "en":
        return "AI fragment and parcel/address review require exactly one selected chunk."
    return "Режимы AI fragment и parcel/address требуют ровно один выбранный чанк."


async def _prepare_selected_chunk_review_previews(
    *,
    job: ProcessingJob,
    selected_region: OfficialRegion,
    selected_chunk: RegionChunk,
    parcel_provider: ParcelProviderPort,
    imagery_provider: ImageryProviderPort,
    object_storage: ObjectStoragePort,
    spatial_planning_agent: GeoSpatialPlanningAgentPort,
    now_iso: str,
) -> ProcessingJob:
    """Precompute chunk-level cadastral and fragment previews before mode selection."""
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
    stage1_fragments = await plan_chunk_puzzle_fragments(
        scope_id=selected_chunk.chunk_id,
        chunk_id=selected_chunk.chunk_id,
        region_name=selected_region.official_name,
        parcels=chunk_parcels,
        imagery_provider=imagery_provider,
        planning_agent=spatial_planning_agent,
        planning_image_bytes=cadastre_preview_frame.image_bytes,
        job_id=job.job_id,
    )
    _planned_frame, planned_fragments_link = await fetch_and_store_selected_chunk_planned_fragments_preview(
        job_id=job.job_id,
        fragment=chunk_fragment,
        chunk=selected_chunk,
        fragments=stage1_fragments,
        imagery_provider=imagery_provider,
        object_storage=object_storage,
        frame=cadastre_preview_frame,
    )
    return job.model_copy(
        update={
            "source_image_link": cadastre_preview_link,
            "source_image_fragment_id": selected_chunk.chunk_id,
            "stage1_planning_image_link": planned_fragments_link,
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
            "Specify the lot/plan or address, for example: 1RP100001 or 12 Riverwalk Drive. "
            "Use Back to return to the review menu."
        )
    return "Укажите lot/plan или адрес, например: 1RP100001 или 12 Riverwalk Drive. Нажмите «Возврат», чтобы вернуться в меню."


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
            "1. whole chunk - run Stage 1 screening, then Stage 2 for candidates.",
            "2. AI fragment - skip Stage 1 and review one planner fragment directly.",
            "3. lot/plan or address - skip Stage 1 and review one cadastral parcel directly.",
            "Reply with whole chunk, AI fragment, or lot/plan/address.",
        ])
    return "\n".join([
        "чанк выбран.",
        f"Job ID: {job.job_id}",
        f"Район: {job.selected_region_name}",
        f"Чанки: {chunk_text}",
        "Выберите режим проверки:",
        "1. whole chunk - Stage 1 screening, затем Stage 2 для кандидатов.",
        "2. AI fragment - пропустить Stage 1 и проверить один fragment напрямую.",
        "3. lot/plan или address - пропустить Stage 1 и проверить один cadastral parcel напрямую.",
        "Ответьте: whole chunk, AI fragment или lot/plan/address.",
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

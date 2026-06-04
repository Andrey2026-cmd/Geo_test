"""Confirmation reply helpers for Geo-AI ingress orchestration."""
from __future__ import annotations

from src.domain.contracts.geo_ports import (
    ChunkMapRendererPort,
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
from src.domain.jobs import ProcessingJob, TaskError
from src.domain.pipeline_status import PipelineResult
from src.services.geo_processing.chunk_flow import build_chunk_selection_job, ensure_region_chunk_map
from src.services.geo_processing.chunk_mode_flow import handle_chunk_mode_flow
from src.services.geo_processing.confirmation_flow_support import build_cancelled_job, build_queued_job, resolve_confirmed_region
from src.services.geo_processing.messaging import send_message_safely
from src.use_cases.geo_intake import classify_confirmation_reply
from src.use_cases.task_status import (
    build_chunk_map_ready_message,
    build_chunk_selection_keyboard,
    build_chunk_processing_started_message,
    build_region_received_message,
    build_task_confirmed_message,
)


async def handle_confirmation_reply(
    *,
    job: ProcessingJob,
    raw_text: str,
    messaging_channel: MessagingChannelPort,
    task_repository: TaskStateRepositoryPort,
    region_resolver: RegionResolverPort,
    parcel_provider: ParcelProviderPort,
    region_chunk_map_repository: RegionChunkMapRepositoryPort,
    imagery_provider: ImageryProviderPort,
    image_annotator: ImageAnnotationPort,
    chunk_map_renderer: ChunkMapRendererPort,
    object_storage: ObjectStoragePort,
    vision_analyzer: VisionAnalyzerPort,
    scoring_settings_provider: ScoringSettingsProviderPort,
    result_export_settings_provider: ResultExportSettingsProviderPort,
    result_exporter: ResultExporterPort,
    geo_intake_agent: GeoIntakeAgentPort,
    spatial_planning_agent: GeoSpatialPlanningAgentPort,
    clock: ClockPort,
    language: str = "ru",
) -> PipelineResult:
    """Handle YES/NO or option replies for an awaiting-confirmation job."""
    decision, selected_index = classify_confirmation_reply(job, raw_text)
    if decision == "cancel":
        cancelled_job = build_cancelled_job(job, now_iso=clock.now_iso())
        await task_repository.save_job(cancelled_job)
        sent, cancelled_job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=(
                f"Task cancelled.\nJob ID: {job.job_id}"
                if language == "en"
                else f"Задача отменена.\nJob ID: {job.job_id}"
            ),
            context="task_cancelled_message",
            job=cancelled_job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Task cancelled" if sent else "Task cancellation delivery failed",
        )

    if decision != "confirm" or selected_index is None:
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=(
                "Confirmation not understood. Reply YES, NO, or the option number shown in the previous message."
                if language == "en"
                else "Подтверждение не распознано. Ответьте YES, NO или номером варианта из предыдущего сообщения."
            ),
            context="confirmation_not_understood_message",
        )
        return PipelineResult(
            status="degraded",
            reply_text="Confirmation input invalid" if sent else "Confirmation error delivery failed",
        )

    selected_region_name = job.confirmation_options[selected_index]
    selected_region_id = (
        job.confirmation_region_ids[selected_index]
        if selected_index < len(job.confirmation_region_ids)
        else selected_region_name.upper().replace(" ", "_")
    )
    resolved_regions = await region_resolver.resolve(selected_region_name)
    selected_region = resolve_confirmed_region(
        resolved_regions=resolved_regions,
        selected_region_id=selected_region_id,
    )
    if selected_region is None:
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=(
                "The official region could not be reloaded for parcel planning. Try /new_task again."
                if language == "en"
                else "Не удалось повторно загрузить официальный район для планирования участков. Попробуйте /new_task заново."
            ),
            context="confirmed_region_reload_failed_message",
        )
        return PipelineResult(
            status="failed" if sent else "degraded",
            reply_text="Confirmed region reload failed",
        )

    await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=job.chat_id,
        text=build_region_received_message(job, region_name=selected_region.official_name, language=language),
        context="region_received_message",
        job=job,
    )
    try:
        parcels = await parcel_provider.fetch_parcels(selected_region)
    except Exception as exc:
        failed_job = job.model_copy(
            update={
                "status": "failed",
                "errors": [
                    *job.errors,
                    TaskError(
                        code="parcel_fetch_failed",
                        message=str(exc),
                        stage="fetching_parcels",
                        recoverable=False,
                    ),
                ],
                "updated_at": clock.now_iso(),
            }
        )
        await task_repository.save_job(failed_job)
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=(
                "Parcel loading failed for this region. Try another region or rerun later."
                if language == "en"
                else "Не удалось загрузить кадастровые участки для этого района. Попробуйте другой район или повторите позже."
            ),
            context="confirmed_region_parcel_fetch_failed_message",
            job=failed_job,
        )
        return PipelineResult(
            status="failed" if sent else "degraded",
            reply_text="Confirmed region parcel fetch failed" if sent else "Confirmed region parcel fetch failure delivery failed",
            error_type="deterministic_geo_data_failure",
        )
    chunk_map = await ensure_region_chunk_map(
        job_id=job.job_id,
        region=selected_region,
        parcels=parcels,
        region_chunk_map_repository=region_chunk_map_repository,
        imagery_provider=imagery_provider,
        chunk_map_renderer=chunk_map_renderer,
        object_storage=object_storage,
        spatial_planning_agent=spatial_planning_agent,
    )

    if job.selected_chunk_ids:
        confirmed_job = build_chunk_selection_job(
            job,
            region=selected_region,
            parcel_count=len(parcels),
            chunk_map=chunk_map,
            now_iso=clock.now_iso(),
        )
        return await handle_chunk_mode_flow(
            job=confirmed_job,
            raw_text=job.raw_user_input,
            geo_intake_agent=geo_intake_agent,
            region_resolver=region_resolver,
            parcel_provider=parcel_provider,
            region_chunk_map_repository=region_chunk_map_repository,
            imagery_provider=imagery_provider,
            image_annotator=image_annotator,
            object_storage=object_storage,
            vision_analyzer=vision_analyzer,
            scoring_settings_provider=scoring_settings_provider,
            result_export_settings_provider=result_export_settings_provider,
            result_exporter=result_exporter,
            task_repository=task_repository,
            messaging_channel=messaging_channel,
            clock=clock,
            language=language,
        )

    confirmed_job = build_chunk_selection_job(
        job,
        region=selected_region,
        parcel_count=len(parcels),
        chunk_map=chunk_map,
        now_iso=clock.now_iso(),
    )
    await task_repository.save_job(confirmed_job)
    map_sent, _job = await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=job.chat_id,
        text=build_chunk_map_ready_message(confirmed_job, language=language),
        reply_markup=build_chunk_selection_keyboard(language=language),
        context="chunk_map_ready_message",
        job=confirmed_job,
    )
    return PipelineResult(
        status="success" if map_sent else "degraded",
        reply_text="Chunk map confirmed" if map_sent else "Chunk map delivery degraded",
    )

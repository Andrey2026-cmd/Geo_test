"""New-task intake flow helpers for Geo-AI ingress orchestration."""
from __future__ import annotations

import uuid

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
from src.domain.geo import GeoIntakeInterpretation
from src.domain.jobs import ProcessingJob, TaskError
from src.domain.pipeline_status import PipelineResult
from src.services.geo_processing.chunk_flow import build_chunk_selection_job, ensure_region_chunk_map
from src.services.geo_processing.chunk_mode_flow import handle_chunk_mode_flow
from src.services.geo_processing.messaging import send_message_safely
from src.use_cases.geo_intake import build_confirmation_prompt
from src.use_cases.task_status import (
    build_chunk_map_ready_message,
    build_chunk_selection_keyboard,
    build_chunk_processing_started_message,
    build_region_received_message,
    build_task_confirmed_message,
)


async def handle_new_task_request(
    *,
    raw_text: str,
    intake: GeoIntakeInterpretation,
    chat_id: str,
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
    task_repository: TaskStateRepositoryPort,
    messaging_channel: MessagingChannelPort,
    clock: ClockPort,
    language: str = "ru",
) -> PipelineResult:
    """Interpret a new-task region request and start the confirmation stage."""
    region_query = (
        intake.region_candidates[0].official_name
        if intake.region_candidates
        else intake.raw_text
    )
    intake_candidates = intake.region_candidates
    if not intake_candidates:
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=chat_id,
            text=(
                "I could not identify a Queensland suburb from that input. Try /new_task Carrara."
                if language == "en"
                else "Не удалось определить район Queensland из этого ввода. Попробуйте /new_task Carrara."
            ),
            context="no_intake_candidates_message",
        )
        return PipelineResult(
            status="degraded",
            reply_text="No intake candidates" if sent else "No intake candidates delivery failed",
        )

    official_regions = []
    seen_region_ids: set[str] = set()
    for candidate in intake_candidates:
        resolved_regions = await region_resolver.resolve(candidate.official_name or candidate.display_name)
        for region in resolved_regions:
            if region.region_id in seen_region_ids:
                continue
            seen_region_ids.add(region.region_id)
            official_regions.append(region)

    if not official_regions:
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=chat_id,
            text=(
                "I could not resolve that suburb against the official Queensland locality layer."
                if language == "en"
                else "Не удалось сопоставить этот район с официальным слоем населенных пунктов Queensland."
            ),
            context="no_official_regions_message",
        )
        return PipelineResult(
            status="degraded",
            reply_text="No official regions resolved" if sent else "No official regions delivery failed",
        )

    now_iso = clock.now_iso()
    job = ProcessingJob(
        job_id=f"geo-{uuid.uuid4().hex[:12]}",
        chat_id=chat_id,
        status="awaiting_confirmation",
        raw_user_input=raw_text,
        requested_regions=[region_query],
        selected_chunk_ids=sorted(set(intake.chunk_ids)),
        confirmation_options=[region.official_name for region in official_regions],
        confirmation_region_ids=[region.region_id for region in official_regions],
        created_at=now_iso,
        updated_at=now_iso,
    )

    if len(official_regions) == 1:
        selected_region = official_regions[0]
        await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=chat_id,
            text=build_region_received_message(job, region_name=selected_region.official_name, language=language),
            context="region_received_message",
            job=job,
        )
        try:
            parcels = await parcel_provider.fetch_parcels(selected_region)
        except Exception as exc:
            return await _fail_region_preparation(
                job=job,
                chat_id=chat_id,
                task_repository=task_repository,
                messaging_channel=messaging_channel,
                clock=clock,
                language=language,
                error_message=str(exc),
                context="region_parcel_fetch_failed_message",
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
        if intake.chunk_ids:
            chunk_job = build_chunk_selection_job(
                job,
                region=selected_region,
                parcel_count=len(parcels),
                chunk_map=chunk_map,
                now_iso=clock.now_iso(),
            )
            completed_result = await handle_chunk_mode_flow(
                job=chunk_job,
                raw_text=raw_text,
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
            return completed_result

        chunk_job = build_chunk_selection_job(
            job,
            region=selected_region,
            parcel_count=len(parcels),
            chunk_map=chunk_map,
            now_iso=now_iso,
        )
        await task_repository.save_job(chunk_job)
        sent, _saved_job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=chat_id,
            text=build_chunk_map_ready_message(chunk_job, language=language),
            reply_markup=build_chunk_selection_keyboard(language=language),
            context="chunk_map_ready_message",
            job=chunk_job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Chunk map ready" if sent else "Chunk map delivery failed",
        )

    await task_repository.save_job(job)

    prompt = build_confirmation_prompt(
        raw_text=region_query,
        intake_candidates=intake_candidates,
        official_regions=official_regions,
        language=language,
    )
    sent, _job = await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=chat_id,
        text=prompt,
        context="confirmation_prompt",
        job=job,
    )
    return PipelineResult(
        status="success" if sent else "degraded",
        reply_text="Confirmation requested" if sent else "Confirmation delivery failed",
    )


async def _fail_region_preparation(
    *,
    job: ProcessingJob,
    chat_id: str,
    task_repository: TaskStateRepositoryPort,
    messaging_channel: MessagingChannelPort,
    clock: ClockPort,
    language: str,
    error_message: str,
    context: str,
) -> PipelineResult:
    failed_job = job.model_copy(
        update={
            "status": "failed",
            "errors": [
                *job.errors,
                TaskError(
                    code="parcel_fetch_failed",
                    message=error_message,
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
        chat_id=chat_id,
        text=(
            "Parcel loading failed for this region. Try another region or rerun later."
            if language == "en"
            else "Не удалось загрузить кадастровые участки для этого района. Попробуйте другой район или повторите позже."
        ),
        context=context,
        job=failed_job,
    )
    return PipelineResult(
        status="failed" if sent else "degraded",
        reply_text="Region parcel fetch failed" if sent else "Region parcel fetch failure delivery failed",
        error_type="deterministic_geo_data_failure",
    )

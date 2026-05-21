"""Direct cadastral parcel review flow without prior region/chunk processing."""
from __future__ import annotations

from src.domain.contracts.geo_ports import (
    ClockPort,
    ImageAnnotationPort,
    ImageryProviderPort,
    MessagingChannelPort,
    ObjectStoragePort,
    ParcelProviderPort,
    RegionResolverPort,
    ResultExportSettingsProviderPort,
    ResultExporterPort,
    ScoringSettingsProviderPort,
    TaskStateRepositoryPort,
    VisionAnalyzerPort,
)
from src.domain.jobs import ProcessingJob
from src.domain.pipeline_status import PipelineResult
from src.services.geo_processing.direct_parcel_messages import (
    direct_parcel_cancelled_message,
    direct_parcel_cancelled_reply_markup,
    direct_parcel_confirmation_prompt,
    direct_parcel_lookup_failed_prompt,
    direct_parcel_not_found_prompt,
)
from src.services.geo_processing.direct_parcel_flow_support import (
    extract_option_index,
    is_back_to_menu,
    normalize_direct_parcel_query,
    parcel_match_label,
    run_direct_parcel_review_match,
    send_direct_query_prompt,
)
from src.services.geo_processing.messaging import send_message_safely
from src.use_cases.task_status import build_return_only_keyboard


async def handle_direct_parcel_flow(
    *,
    job: ProcessingJob,
    raw_text: str,
    parcel_provider: ParcelProviderPort,
    region_resolver: RegionResolverPort,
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
    """Handle direct cadastral review input or candidate confirmation."""
    if is_back_to_menu(raw_text):
        cancelled_job = job.model_copy(
            update={
                "status": "cancelled",
                "direct_parcel_candidate_ids": [],
                "direct_parcel_candidate_regions": [],
                "direct_parcel_candidate_labels": [],
                "selected_parcel_query": None,
                "selected_parcel_id": None,
                "updated_at": clock.now_iso(),
            }
        )
        await task_repository.save_job(cancelled_job)
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=direct_parcel_cancelled_message(language=language),
            reply_markup=direct_parcel_cancelled_reply_markup(language=language),
            context="direct_parcel_cancelled",
            job=cancelled_job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Direct parcel review cancelled" if sent else "Direct parcel cancellation delivery failed",
        )

    if job.status == "awaiting_direct_parcel_query":
        return await _handle_direct_query(
            job=job,
            raw_text=raw_text,
            parcel_provider=parcel_provider,
            region_resolver=region_resolver,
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

    if job.status != "awaiting_direct_parcel_confirmation":
        return PipelineResult(status="degraded", reply_text="Direct parcel review is not expected right now")

    return await _handle_direct_confirmation(
        job=job,
        raw_text=raw_text,
        parcel_provider=parcel_provider,
        region_resolver=region_resolver,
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


async def _handle_direct_query(
    *,
    job: ProcessingJob,
    raw_text: str,
    parcel_provider: ParcelProviderPort,
    region_resolver: RegionResolverPort,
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
    language: str,
) -> PipelineResult:
    """Resolve a direct parcel query and either confirm or run the review."""
    query = normalize_direct_parcel_query(raw_text)
    if not query:
        return await send_direct_query_prompt(
            job=job,
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            language=language,
            context="direct_parcel_query_missing",
        )

    matches = await parcel_provider.lookup_parcels(query)
    if not matches:
        pending_job = job.model_copy(update={"selected_parcel_query": query, "updated_at": clock.now_iso()})
        await task_repository.save_job(pending_job)
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=direct_parcel_not_found_prompt(query=query, language=language),
            reply_markup=build_return_only_keyboard(language=language),
            context="direct_parcel_not_found",
            job=pending_job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Direct parcel not found" if sent else "Direct parcel not-found delivery failed",
        )

    if len(matches) == 1:
        return await run_direct_parcel_review_match(
            job=job.model_copy(update={"selected_parcel_query": query, "updated_at": clock.now_iso()}),
            query=query,
            match=matches[0],
            region_resolver=region_resolver,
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

    pending_job = job.model_copy(
        update={
            "status": "awaiting_direct_parcel_confirmation",
            "selected_parcel_query": query,
            "direct_parcel_candidate_ids": [match.parcel.parcel_id for match in matches[:9]],
            "direct_parcel_candidate_regions": [match.region_name for match in matches[:9]],
            "direct_parcel_candidate_labels": [parcel_match_label(match) for match in matches[:9]],
            "updated_at": clock.now_iso(),
        }
    )
    await task_repository.save_job(pending_job)
    sent, _job = await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=job.chat_id,
        text=direct_parcel_confirmation_prompt(pending_job.direct_parcel_candidate_labels, language=language),
        reply_markup=build_return_only_keyboard(language=language),
        context="direct_parcel_confirmation_prompt",
        job=pending_job,
    )
    return PipelineResult(
        status="success" if sent else "degraded",
        reply_text="Direct parcel confirmation requested" if sent else "Direct parcel confirmation delivery failed",
    )


async def _handle_direct_confirmation(
    *,
    job: ProcessingJob,
    raw_text: str,
    parcel_provider: ParcelProviderPort,
    region_resolver: RegionResolverPort,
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
    language: str,
) -> PipelineResult:
    """Validate parcel confirmation input and continue with direct review."""
    selected_index = extract_option_index(raw_text)
    if selected_index is None or selected_index > len(job.direct_parcel_candidate_ids):
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=direct_parcel_confirmation_prompt(job.direct_parcel_candidate_labels, language=language),
            reply_markup=build_return_only_keyboard(language=language),
            context="direct_parcel_confirmation_invalid",
            job=job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Direct parcel confirmation required" if sent else "Direct parcel invalid confirmation delivery failed",
        )

    match = await parcel_provider.get_parcel_by_id(job.direct_parcel_candidate_ids[selected_index - 1])
    if match is None:
        sent, _job = await send_message_safely(
            messaging_channel=messaging_channel,
            task_repository=task_repository,
            clock=clock,
            chat_id=job.chat_id,
            text=direct_parcel_lookup_failed_prompt(language=language),
            reply_markup=build_return_only_keyboard(language=language),
            context="direct_parcel_confirmation_reload_failed",
            job=job,
        )
        return PipelineResult(
            status="degraded",
            reply_text="Direct parcel candidate could not be reloaded" if sent else "Direct parcel reload failure delivery failed",
        )

    return await run_direct_parcel_review_match(
        job=job,
        query=job.selected_parcel_query or match.parcel.parcel_id,
        match=match,
        region_resolver=region_resolver,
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

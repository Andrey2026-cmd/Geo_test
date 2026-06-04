"""Support helpers for direct cadastral parcel review flow."""
from __future__ import annotations

import re
import uuid

from src.domain.contracts.geo_ports import (
    ClockPort,
    ImageAnnotationPort,
    ImageryProviderPort,
    MessagingChannelPort,
    ObjectStoragePort,
    RegionResolverPort,
    ResultExportSettingsProviderPort,
    ResultExporterPort,
    ScoringSettingsProviderPort,
    TaskStateRepositoryPort,
    VisionAnalyzerPort,
)
from src.domain.geo import CadastralParcel, OfficialRegion, ParcelLookupMatch
from src.domain.jobs import ProcessingJob
from src.domain.pipeline_status import PipelineResult
from src.services.geo_processing.direct_parcel_messages import (
    direct_parcel_completed_message,
    direct_parcel_query_prompt,
    direct_parcel_started_message,
)
from src.services.geo_processing.direct_review_pipeline import run_direct_stage2_review_pipeline
from src.services.geo_processing.messaging import send_message_safely
from src.use_cases.fragment_processing import build_candidate_review_fragment
from src.use_cases.task_status import build_return_only_keyboard


async def run_direct_parcel_review_match(
    *,
    job: ProcessingJob,
    query: str,
    match: ParcelLookupMatch,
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
    """Run direct parcel review for one resolved global parcel match."""
    region = await resolve_lookup_region(match=match, region_resolver=region_resolver)
    fragment = build_candidate_review_fragment(
        region_id=region.region_id,
        target_parcel_id=match.parcel.parcel_id,
        parcels=[match.parcel],
        context_parcel_limit=1,
    )
    processing_job = job.model_copy(
        update={
            "status": "queued",
            "requested_regions": [region.official_name],
            "selected_region_name": region.official_name,
            "selected_region_id": region.region_id,
            "selection_mode": "cadastral_parcel",
            "selected_parcel_query": query,
            "selected_parcel_id": match.parcel.parcel_id,
            "selected_chunk_ids": [],
            "direct_parcel_candidate_ids": [],
            "direct_parcel_candidate_regions": [],
            "direct_parcel_candidate_labels": [],
            "updated_at": clock.now_iso(),
        }
    )
    await task_repository.save_job(processing_job)
    start_sent, processing_job = await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=job.chat_id,
        text=direct_parcel_started_message(
            job_id=processing_job.job_id,
            parcel=match.parcel,
            region=region,
            language=language,
        ),
        context="direct_parcel_started_message",
        job=processing_job,
    )
    completed_job = await run_direct_stage2_review_pipeline(
        job=processing_job,
        region_name=region.official_name,
        parcels=[match.parcel],
        review_fragment=fragment,
        imagery_provider=imagery_provider,
        image_annotator=image_annotator,
        object_storage=object_storage,
        vision_analyzer=vision_analyzer,
        scoring_settings_provider=scoring_settings_provider,
        result_export_settings_provider=result_export_settings_provider,
        result_exporter=result_exporter,
        selection_mode="cadastral_parcel",
        now_iso=clock.now_iso(),
    )
    await task_repository.save_job(completed_job)
    final_sent, completed_job = await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=job.chat_id,
        text=direct_parcel_completed_message(
            job=completed_job,
            parcel=match.parcel,
            region=region,
            language=language,
        ),
        context="direct_parcel_completed_message",
        job=completed_job,
    )
    return PipelineResult(
        status="success" if start_sent and final_sent and completed_job.status != "failed" else "degraded",
        reply_text="Direct parcel review completed" if final_sent else "Direct parcel review delivery failed",
    )


async def resolve_lookup_region(
    *,
    match: ParcelLookupMatch,
    region_resolver: RegionResolverPort,
) -> OfficialRegion:
    """Resolve the looked-up locality into the official region model when possible."""
    resolved_regions = await region_resolver.resolve(match.region_name)
    if resolved_regions:
        return resolved_regions[0]
    return OfficialRegion(
        region_id=match.region_name,
        official_name=match.region_name,
        state="QLD",
        boundary={
            "geometry_type": "polygon",
            "rings": [[match.parcel.geometry.centroid, match.parcel.geometry.centroid, match.parcel.geometry.centroid]],
            "source_crs": match.parcel.geometry.source_crs,
        },
        source="direct_parcel_lookup_fallback",
    )


def extract_option_index(raw_text: str) -> int | None:
    """Extract a 1-based option index from free-form Telegram text."""
    matches = [int(value) for value in re.findall(r"\b\d+\b", str(raw_text or "").strip()) if int(value) > 0]
    return matches[0] if matches else None


def normalize_direct_parcel_query(raw_text: str) -> str:
    """Normalize the direct parcel query entered by the user."""
    normalized = " ".join(str(raw_text or "").strip().split())
    if _is_direct_parcel_mode_button_text(normalized):
        return ""
    lowered = normalized.lower()
    for prefix in (
        "parcel ",
        "parcel: ",
        "address ",
        "address: ",
        "lot plan ",
        "lot plan: ",
        "lot/plan ",
        "lot/plan: ",
        "lot_plan ",
        "lot_plan: ",
        "lotplan ",
        "lotplan: ",
        "cadastre ",
        "cadastre: ",
        "кадастр ",
        "адрес ",
        "лот план ",
        "лот план: ",
    ):
        if lowered.startswith(prefix):
            candidate = normalized[len(prefix):].strip()
            if candidate:
                return candidate
    return normalized


def _is_direct_parcel_mode_button_text(raw_text: str) -> bool:
    """Return True when the input is a review-mode button, not a parcel lookup query."""
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    return normalized in {
        "проверить lot/plan",
        "check lot/plan",
        "кадастровый адрес",
        "cadastral address",
    }


def parcel_match_label(match: ParcelLookupMatch) -> str:
    """Build one compact candidate label for Telegram confirmation."""
    address = str(match.parcel.address_text or "").strip() or f"Parcel {match.parcel.parcel_id}"
    lot_plan = str(match.parcel.lot_plan or "").strip()
    if lot_plan:
        return f"{address} | {lot_plan} | {match.region_name}"
    return f"{address} | {match.region_name}"


def is_back_to_menu(raw_text: str) -> bool:
    """Return True when the user wants to abandon direct parcel review."""
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    return normalized in {"возврат", "назад", "back"}


async def start_direct_parcel_review_job(
    *,
    raw_text: str,
    chat_id: str,
    task_repository: TaskStateRepositoryPort,
    messaging_channel: MessagingChannelPort,
    clock: ClockPort,
    prompt_user: bool = True,
    language: str = "ru",
) -> PipelineResult:
    """Create a direct parcel review job and optionally prompt for parcel input."""
    now_iso = clock.now_iso()
    job = ProcessingJob(
        job_id=f"geo-{uuid.uuid4().hex[:12]}",
        chat_id=chat_id,
        status="awaiting_direct_parcel_query",
        raw_user_input=raw_text,
        requested_regions=["direct_cadastral_review"],
        selected_chunk_ids=[],
        created_at=now_iso,
        updated_at=now_iso,
    )
    await task_repository.save_job(job)
    if not prompt_user:
        return PipelineResult(status="success", reply_text="Direct parcel review job created")
    return await send_direct_query_prompt(
        job=job,
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        language=language,
        context="direct_parcel_query_prompt",
    )


async def send_direct_query_prompt(
    *,
    job: ProcessingJob,
    messaging_channel: MessagingChannelPort,
    task_repository: TaskStateRepositoryPort,
    clock: ClockPort,
    language: str,
    context: str,
) -> PipelineResult:
    """Send the direct parcel query prompt with the return keyboard."""
    sent, _job = await send_message_safely(
        messaging_channel=messaging_channel,
        task_repository=task_repository,
        clock=clock,
        chat_id=job.chat_id,
        text=direct_parcel_query_prompt(language=language),
        reply_markup=build_return_only_keyboard(language=language),
        context=context,
        job=job,
    )
    return PipelineResult(
        status="success" if sent else "degraded",
        reply_text="Direct parcel query required" if sent else "Direct parcel query prompt failed",
    )


def is_direct_parcel_entry_text(raw_text: str) -> bool:
    """Return True when the user explicitly wants direct parcel review from Telegram."""
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    if normalized in {"кадастровый адрес", "cadastral address", "проверить lot/plan", "check lot/plan"}:
        return True
    if re.search(r"\b(parcel|address|lot\s*plan|lot/plan|lot_plan|lotplan|cadastre|кадастр|адрес|участок|лот\s*план)\b", normalized):
        return "chunk" not in normalized and "чанк" not in normalized
    return False

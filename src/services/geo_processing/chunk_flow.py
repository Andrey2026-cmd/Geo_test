"""Backend-owned manual chunk map preparation and chunk execution flow."""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

import httpx

from src.domain.contracts.geo_ports import (
    ChunkMapRendererPort,
    GeoSpatialPlanningAgentPort,
    ImageAnnotationPort,
    ImageryProviderPort,
    ObjectStoragePort,
    RegionChunkMapRepositoryPort,
    ResultExportSettingsProviderPort,
    ResultExporterPort,
    ScoringSettingsProviderPort,
    TaskStateRepositoryPort,
    VisionAnalyzerPort,
)
from src.domain.geo import CadastralParcel, Coordinate, MapFragment, OfficialRegion, RegionChunk, RegionChunkMap
from src.domain.imagery import ImageryRequest
from src.domain.jobs import ProcessingJob, TaskError
from src.services.geo_processing.spatial_planning import plan_region_chunk_map
from src.services.geo_processing.stage1_fragment_planner import build_stage1_fragments
from src.services.geo_processing.two_stage_region_pipeline import WholeChunkBatchFailure, run_two_stage_region_pipeline
from src.use_cases.imagery import (
    fetch_and_store_selected_chunk_cadastre_preview,
    fetch_and_store_selected_chunk_preview,
    fetch_fragment_frame,
)
from src.services.geo_processing.artifact_paths import build_region_chunk_map_artifact_path

logger = logging.getLogger(__name__)


async def ensure_region_chunk_map(
    *,
    job_id: str | None,
    region: OfficialRegion,
    parcels: list[CadastralParcel],
    region_chunk_map_repository: RegionChunkMapRepositoryPort,
    imagery_provider: ImageryProviderPort,
    chunk_map_renderer: ChunkMapRendererPort,
    object_storage: ObjectStoragePort,
    spatial_planning_agent: GeoSpatialPlanningAgentPort,
) -> RegionChunkMap:
    """Load the canonical chunk map or build/store it deterministically for the region."""
    existing = await region_chunk_map_repository.get_chunk_map(region.region_id)
    if (
        existing is not None
        and existing.chunk_layout_version == "chunk_layout_v2_backend"
        and existing.total_parcel_count == len(parcels)
        and existing.chunk_count == len(existing.chunks)
    ):
        if existing.map_image_link is None or await _drive_link_is_live(existing.map_image_link):
            return existing
        logger.warning(
            "CHUNK_MAP_ARTIFACT_MISSING_REBUILDING",
            extra={
                "job_id": job_id,
                "region_id": region.region_id,
                "region_name": region.official_name,
                "chunk_map_link": existing.map_image_link,
            },
        )

    chunk_map = await plan_region_chunk_map(
        region_id=region.region_id,
        region_name=region.official_name,
        parcels=parcels,
        imagery_provider=imagery_provider,
        planning_agent=spatial_planning_agent,
        job_id=job_id,
    )
    if chunk_map.chunks:
        bbox_min, bbox_max = _chunk_map_bounds(chunk_map)
        frame = await imagery_provider.fetch_frame(
            ImageryRequest(
                fragment_id=f"{region.region_id}-chunk-map",
                bbox_min=bbox_min,
                bbox_max=bbox_max,
                width_px=1800,
                height_px=1200,
            )
        )
        image_bytes = await chunk_map_renderer.render(
            chunk_map,
            frame,
            {parcel.parcel_id: parcel for parcel in parcels},
        )
        map_image_link = await object_storage.store_bytes(
            path=build_region_chunk_map_artifact_path(region_name=region.official_name),
            content=image_bytes,
            content_type="image/png",
        )
        chunk_map = chunk_map.model_copy(update={"map_image_link": map_image_link})
    await region_chunk_map_repository.save_chunk_map(chunk_map)
    return chunk_map


async def _drive_link_is_live(link: str) -> bool:
    """Return True when a previously published Drive link still resolves."""
    normalized = str(link or "").strip()
    if not normalized:
        return False
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            response = await client.get(normalized)
    except httpx.HTTPError:
        return False
    if response.status_code >= 400:
        return False
    body = response.text.lower()
    return "file not found" not in body and "does not exist" not in body and "not found" not in body


def _chunk_map_bounds(chunk_map: RegionChunkMap) -> tuple[Coordinate, Coordinate]:
    min_lon = min(chunk.bbox_min.longitude for chunk in chunk_map.chunks)
    max_lon = max(chunk.bbox_max.longitude for chunk in chunk_map.chunks)
    min_lat = min(chunk.bbox_min.latitude for chunk in chunk_map.chunks)
    max_lat = max(chunk.bbox_max.latitude for chunk in chunk_map.chunks)
    return (
        Coordinate(longitude=min_lon, latitude=min_lat),
        Coordinate(longitude=max_lon, latitude=max_lat),
    )


def build_chunk_selection_job(
    job: ProcessingJob,
    *,
    region: OfficialRegion,
    parcel_count: int,
    chunk_map: RegionChunkMap,
    now_iso: str,
) -> ProcessingJob:
    """Return the task state after the backend has prepared a persistent chunk map."""
    return job.model_copy(
        update={
            "status": "awaiting_chunk_selection",
            "selected_region_name": region.official_name,
            "selected_region_id": region.region_id,
            "parcel_count": parcel_count,
            "chunk_count": chunk_map.chunk_count,
            "chunk_map_link": chunk_map.map_image_link,
            "updated_at": now_iso,
        }
    )


def _append_preview_upload_error(
    job: ProcessingJob,
    *,
    chunk_id: str,
    message: str,
    now_iso: str,
) -> ProcessingJob:
    """Record a recoverable selected-chunk preview artifact failure."""
    return append_job_error(
        job,
        code="selected_chunk_preview_upload_failed",
        message=f"{chunk_id}: {message}",
        stage="artifact_export",
        recoverable=True,
        now_iso=now_iso,
    )


async def run_selected_chunks(
    *,
    job: ProcessingJob,
    region: OfficialRegion,
    parcels: list[CadastralParcel],
    selected_chunk_ids: list[int],
    region_chunk_map_repository: RegionChunkMapRepositoryPort,
    chunk_map: RegionChunkMap,
    imagery_provider: ImageryProviderPort,
    image_annotator: ImageAnnotationPort,
    object_storage: ObjectStoragePort,
    vision_analyzer: VisionAnalyzerPort,
    scoring_settings_provider: ScoringSettingsProviderPort,
    result_export_settings_provider: ResultExportSettingsProviderPort,
    result_exporter: ResultExporterPort,
    task_repository: TaskStateRepositoryPort,
    progress_callback: Callable[[ProcessingJob], Awaitable[None]] | None = None,
    resume_failed_batch: bool = False,
    now_iso: str,
) -> tuple[ProcessingJob, RegionChunkMap]:
    """Run two-stage screening only for explicitly selected chunks."""
    selected_chunks = [chunk for chunk in chunk_map.chunks if chunk.chunk_index in set(selected_chunk_ids)]
    if not selected_chunks:
        raise ValueError("No valid region chunks were selected for processing")

    parcel_lookup = {parcel.parcel_id: parcel for parcel in parcels}
    updated_job = job.model_copy(
        update={
            "status": "queued",
            "selected_region_name": region.official_name,
            "selected_region_id": region.region_id,
            "selected_chunk_ids": sorted({chunk.chunk_index for chunk in selected_chunks}),
            "chunk_count": chunk_map.chunk_count,
            "chunk_map_link": chunk_map.map_image_link,
            "parcel_count": len(parcels),
            "updated_at": now_iso,
        }
    )
    updated_chunk_map = chunk_map
    total_fragments = 0
    total_stage1_puzzle_fragments = 0
    total_stage1_candidates = 0
    total_stage2_reviews = 0

    for chunk in selected_chunks:
        if resume_failed_batch and chunk.status in {"completed", "partial"}:
            continue
        chunk_parcels = [parcel_lookup[parcel_id] for parcel_id in chunk.parcel_ids if parcel_id in parcel_lookup]
        chunk_fragment = MapFragment(
            fragment_id=chunk.chunk_id,
            region_id=chunk.region_id,
            parcel_ids=chunk.parcel_ids,
            analysis_parcel_ids=chunk.parcel_ids,
            deferred_parcel_ids=[],
            bbox_min=chunk.bbox_min,
            bbox_max=chunk.bbox_max,
            target_width_px=1800,
            target_height_px=1200,
        )
        try:
            batch_progress_callback = progress_callback or task_repository.save_job
            error_count_before = len(updated_job.errors)
            raw_chunk_frame = await fetch_fragment_frame(fragment=chunk_fragment, imagery_provider=imagery_provider)
            try:
                cadastre_preview_frame, cadastre_preview_link = await fetch_and_store_selected_chunk_cadastre_preview(
                    job_id=job.job_id,
                    fragment=chunk_fragment,
                    chunk=chunk,
                    parcels=chunk_parcels,
                    imagery_provider=imagery_provider,
                    object_storage=object_storage,
                    frame=raw_chunk_frame,
                )
            except Exception as exc:  # noqa: BLE001
                logger.exception(
                    "SELECTED_CHUNK_LOT_PLAN_PREVIEW_FAILED",
                    extra={
                        "job_id": job.job_id,
                        "chunk_id": chunk.chunk_id,
                        "chunk_index": chunk.chunk_index,
                        "parcel_count": len(chunk_parcels),
                        "error": str(exc),
                    },
                )
                cadastre_preview_frame = raw_chunk_frame
                cadastre_preview_link = None
                updated_job = _append_preview_upload_error(
                    updated_job,
                    chunk_id=chunk.chunk_id,
                    message=str(exc),
                    now_iso=now_iso,
                )
            stage1_fragments = build_stage1_fragments(
                scope_id=chunk.chunk_id,
                parcels=chunk_parcels,
                job_id=job.job_id,
                chunk_id=chunk.chunk_id,
            )
            resume_batch_index = None
            if resume_failed_batch and job.failed_batch_index is not None and chunk.status == "failed":
                resume_batch_index = job.failed_batch_index
            chunk_job = await run_two_stage_region_pipeline(
                job=updated_job,
                region_name=region.official_name,
                parcels=chunk_parcels,
                execution_scope_id=chunk.chunk_id,
                source_image_link=cadastre_preview_link,
                source_image_fragment_id=chunk.chunk_id,
                imagery_provider=imagery_provider,
                image_annotator=image_annotator,
                object_storage=object_storage,
                vision_analyzer=vision_analyzer,
                scoring_settings_provider=scoring_settings_provider,
                result_export_settings_provider=result_export_settings_provider,
                result_exporter=result_exporter,
                stage1_fragments=stage1_fragments,
                selected_chunk_index=chunk.chunk_index,
                chunk_map_link=chunk_map.map_image_link,
                resume_from_batch_index=resume_batch_index,
                progress_callback=batch_progress_callback,
                now_iso=now_iso,
            )
        except WholeChunkBatchFailure as exc:
            updated_chunk_map = _replace_chunk_status(updated_chunk_map, chunk.chunk_index, "failed")
            updated_job = append_job_error(
                exc.job.model_copy(
                    update={
                        "status": "failed",
                        "fragment_count": exc.job.fragment_count,
                        "stage1_puzzle_fragment_count": exc.job.stage1_puzzle_fragment_count,
                        "stage1_candidate_count": exc.job.stage1_candidate_count,
                        "stage2_review_count": exc.job.stage2_review_count,
                    }
                ),
                code="whole_chunk_batch_failed",
                message=str(exc),
                stage=exc.stage,
                recoverable=True,
                now_iso=now_iso,
            )
            await region_chunk_map_repository.save_chunk_map(updated_chunk_map)
            await task_repository.save_job(updated_job)
            return updated_job, updated_chunk_map
        except Exception as exc:  # noqa: BLE001
            updated_chunk_map = _replace_chunk_status(updated_chunk_map, chunk.chunk_index, "failed")
            updated_job = append_job_error(
                updated_job.model_copy(
                    update={
                        "status": "failed",
                        "fragment_count": total_fragments,
                        "stage1_puzzle_fragment_count": total_stage1_puzzle_fragments,
                        "stage1_candidate_count": total_stage1_candidates,
                        "stage2_review_count": total_stage2_reviews,
                    }
                ),
                code="stage1_batch_builder_failed",
                message=str(exc),
                stage="stage1_screening",
                recoverable=False,
                now_iso=now_iso,
            )
            await region_chunk_map_repository.save_chunk_map(updated_chunk_map)
            return updated_job, updated_chunk_map
        total_fragments += chunk_job.fragment_count or 0
        total_stage1_puzzle_fragments += chunk_job.stage1_puzzle_fragment_count or chunk_job.fragment_count or 0
        total_stage1_candidates += chunk_job.stage1_candidate_count or 0
        total_stage2_reviews += chunk_job.stage2_review_count or 0
        chunk_status = "partial" if len(chunk_job.errors) > error_count_before else "completed"
        updated_chunk_map = _replace_chunk_status(updated_chunk_map, chunk.chunk_index, chunk_status)
        updated_job = updated_job.model_copy(
            update={
                "errors": chunk_job.errors,
                "status": chunk_job.status,
                "source_image_link": chunk_job.source_image_link,
                "source_image_fragment_id": chunk_job.source_image_fragment_id,
                "stage1_planning_image_link": None,
                "total_fragments": chunk_job.total_fragments,
                "batch_size": chunk_job.batch_size,
                "total_batches": chunk_job.total_batches,
                "completed_batches": chunk_job.completed_batches,
                "current_batch_index": chunk_job.current_batch_index,
                "last_completed_batch_index": chunk_job.last_completed_batch_index,
                "last_completed_fragment_index": chunk_job.last_completed_fragment_index,
                "failed_batch_index": chunk_job.failed_batch_index,
                "batch_run_status": chunk_job.batch_run_status,
                "stage1_total_parcel_count": chunk_job.stage1_total_parcel_count,
                "stage1_processed_parcel_count": chunk_job.stage1_processed_parcel_count,
                "stage1_current_batch_parcel_count": chunk_job.stage1_current_batch_parcel_count,
                "stage1_last_batch_parcel_count": chunk_job.stage1_last_batch_parcel_count,
                "stage1_last_batch_candidate_count": chunk_job.stage1_last_batch_candidate_count,
                "stage1_sheet_exported": chunk_job.stage1_sheet_exported,
                "stage2_sheet_exported": chunk_job.stage2_sheet_exported,
                "results_sheet_exported": chunk_job.results_sheet_exported,
                "preview_result_row_count": chunk_job.preview_result_row_count,
                "updated_at": now_iso,
            }
        )

    await region_chunk_map_repository.save_chunk_map(updated_chunk_map)
    final_status = "partial" if updated_job.errors else "completed"
    return (
        updated_job.model_copy(
            update={
                "status": final_status,
                "fragment_count": total_fragments,
                "stage1_puzzle_fragment_count": total_stage1_puzzle_fragments,
                "stage1_candidate_count": total_stage1_candidates,
                "stage2_review_count": total_stage2_reviews,
                "stage1_sheet_exported": total_stage1_candidates > 0,
                "stage2_sheet_exported": total_stage2_reviews > 0,
                "results_sheet_exported": total_fragments > 0,
                "preview_result_row_count": total_fragments,
                "stage1_total_parcel_count": updated_job.stage1_total_parcel_count,
                "stage1_processed_parcel_count": updated_job.stage1_processed_parcel_count,
                "stage1_current_batch_parcel_count": updated_job.stage1_current_batch_parcel_count,
                "stage1_last_batch_parcel_count": updated_job.stage1_last_batch_parcel_count,
                "stage1_last_batch_candidate_count": updated_job.stage1_last_batch_candidate_count,
                "stage1_planning_image_link": updated_job.stage1_planning_image_link,
                "updated_at": now_iso,
            }
        ),
        updated_chunk_map,
    )


def _replace_chunk_status(chunk_map: RegionChunkMap, chunk_index: int, status: str) -> RegionChunkMap:
    updated_chunks: list[RegionChunk] = []
    for chunk in chunk_map.chunks:
        if chunk.chunk_index == chunk_index:
            updated_chunks.append(chunk.model_copy(update={"status": status}))
            continue
        updated_chunks.append(chunk)
    return chunk_map.model_copy(update={"chunks": updated_chunks})


def append_job_error(
    job: ProcessingJob,
    *,
    code: str,
    message: str,
    stage: str,
    recoverable: bool,
    now_iso: str,
) -> ProcessingJob:
    """Append a structured backend-owned task error."""
    return job.model_copy(
        update={
            "errors": [
                *job.errors,
                TaskError(code=code, message=message, stage=stage, recoverable=recoverable),
            ],
            "updated_at": now_iso,
        }
    )

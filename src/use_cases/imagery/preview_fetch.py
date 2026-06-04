"""Imagery fetch/store helpers for parcel-aware processing."""
from __future__ import annotations

import logging

from src.domain.contracts.geo_ports import ImageryProviderPort, ObjectStoragePort
from src.domain.geo import CadastralParcel, MapFragment, RegionChunk
from src.domain.imagery import ImageryFrame, ImageryRequest
from src.services.geo_processing.artifact_paths import (
    build_selected_chunk_cadastre_artifact_path,
    build_selected_chunk_fragments_artifact_path,
    build_selected_chunk_overview_artifact_path,
)
from src.services.geo_processing.selected_chunk_preview import (
    render_selected_chunk_cadastre_preview,
    render_selected_chunk_preview,
    render_selected_chunk_planned_fragments_preview,
)

logger = logging.getLogger(__name__)


async def fetch_fragment_frame(
    *,
    fragment: MapFragment,
    imagery_provider: ImageryProviderPort,
) -> ImageryFrame:
    """Fetch one fragment image without performing any storage side effect."""
    return await imagery_provider.fetch_frame(
        ImageryRequest(
            fragment_id=fragment.fragment_id,
            bbox_min=fragment.bbox_min,
            bbox_max=fragment.bbox_max,
            width_px=fragment.target_width_px,
            height_px=fragment.target_height_px,
        )
    )


async def store_fragment_frame(
    *,
    job_id: str,
    fragment: MapFragment,
    frame: ImageryFrame,
    object_storage: ObjectStoragePort,
    folder: str = "source",
    artifact_name: str | None = None,
    absolute_folder: bool = False,
) -> str:
    """Store one already-fetched fragment image into Drive and return its public link."""
    path = (
        f"{folder.strip('/')}/{artifact_name or f'{fragment.fragment_id}.jpg'}"
        if absolute_folder
        else f"jobs/{job_id}/{folder}/{artifact_name or f'{fragment.fragment_id}.jpg'}"
    )
    return await object_storage.store_bytes(
        path=path,
        content=frame.image_bytes,
        content_type=frame.content_type,
    )


async def fetch_and_store_fragment_preview(
    *,
    job_id: str,
    fragment: MapFragment,
    imagery_provider: ImageryProviderPort,
    object_storage: ObjectStoragePort,
    folder: str = "source",
    artifact_name: str | None = None,
    absolute_folder: bool = False,
) -> tuple[ImageryFrame, str]:
    """Fetch one fragment image and store it in Drive for operational verification."""
    frame = await fetch_fragment_frame(fragment=fragment, imagery_provider=imagery_provider)
    artifact_link = await store_fragment_frame(
        job_id=job_id,
        fragment=fragment,
        frame=frame,
        object_storage=object_storage,
        folder=folder,
        artifact_name=artifact_name,
        absolute_folder=absolute_folder,
    )
    return frame, artifact_link


async def fetch_and_store_selected_chunk_preview(
    *,
    job_id: str,
    fragment: MapFragment,
    chunk: RegionChunk,
    stage1_fragments: list[MapFragment] | None = None,
    imagery_provider: ImageryProviderPort,
    object_storage: ObjectStoragePort,
    frame: ImageryFrame | None = None,
) -> tuple[ImageryFrame, str]:
    """Fetch one selected chunk image, overlay the chunk breakdown, and store it in Drive."""
    frame = frame or await fetch_fragment_frame(fragment=fragment, imagery_provider=imagery_provider)
    preview_bytes = render_selected_chunk_preview(frame=frame, chunk=chunk, fragments=stage1_fragments)
    preview_frame = frame.model_copy(
        update={
            "image_bytes": preview_bytes,
            "content_type": "image/png",
        }
    )
    artifact_link = await object_storage.store_bytes(
        path=build_selected_chunk_overview_artifact_path(
            region_name=chunk.region_name,
            chunk_index=chunk.chunk_index,
        ),
        content=preview_frame.image_bytes,
        content_type=preview_frame.content_type,
    )
    return preview_frame, artifact_link


async def fetch_and_store_selected_chunk_cadastre_preview(
    *,
    job_id: str,
    fragment: MapFragment,
    chunk: RegionChunk,
    parcels: list[CadastralParcel],
    imagery_provider: ImageryProviderPort,
    object_storage: ObjectStoragePort,
    frame: ImageryFrame | None = None,
) -> tuple[ImageryFrame, str]:
    """Fetch one selected chunk image, overlay cadastral parcels, and store it in Drive."""
    logger.info(
        "SELECTED_CHUNK_LOT_PLAN_PREVIEW_STARTED",
        extra={
            "job_id": job_id,
            "chunk_id": chunk.chunk_id,
            "chunk_index": chunk.chunk_index,
            "parcel_count": len(parcels),
        },
    )
    frame = frame or await fetch_fragment_frame(fragment=fragment, imagery_provider=imagery_provider)
    preview_bytes = render_selected_chunk_cadastre_preview(frame=frame, chunk=chunk, parcels=parcels)
    preview_frame = frame.model_copy(
        update={
            "image_bytes": preview_bytes,
            "content_type": "image/png",
        }
    )
    artifact_link = await object_storage.store_bytes(
        path=build_selected_chunk_cadastre_artifact_path(
            region_name=chunk.region_name,
            chunk_index=chunk.chunk_index,
        ),
        content=preview_frame.image_bytes,
        content_type=preview_frame.content_type,
    )
    logger.info(
        "SELECTED_CHUNK_LOT_PLAN_PREVIEW_UPLOADED",
        extra={
            "job_id": job_id,
            "chunk_id": chunk.chunk_id,
            "chunk_index": chunk.chunk_index,
            "parcel_count": len(parcels),
            "artifact_link": artifact_link,
        },
    )
    return preview_frame, artifact_link


async def fetch_and_store_selected_chunk_planned_fragments_preview(
    *,
    job_id: str,
    fragment: MapFragment,
    chunk: RegionChunk,
    fragments: list[MapFragment],
    imagery_provider: ImageryProviderPort,
    object_storage: ObjectStoragePort,
    frame: ImageryFrame | None = None,
) -> tuple[ImageryFrame, str]:
    """Fetch one selected chunk image, overlay planned Stage 1 fragments, and store it in Drive."""
    frame = frame or await fetch_fragment_frame(fragment=fragment, imagery_provider=imagery_provider)
    preview_bytes = render_selected_chunk_planned_fragments_preview(frame=frame, chunk=chunk, fragments=fragments)
    preview_frame = frame.model_copy(
        update={
            "image_bytes": preview_bytes,
            "content_type": "image/png",
        }
    )
    artifact_link = await object_storage.store_bytes(
        path=build_selected_chunk_fragments_artifact_path(
            region_name=chunk.region_name,
            chunk_index=chunk.chunk_index,
        ),
        content=preview_frame.image_bytes,
        content_type=preview_frame.content_type,
    )
    return preview_frame, artifact_link

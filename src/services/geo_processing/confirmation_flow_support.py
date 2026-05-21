"""Support helpers for Geo-AI confirmation handling."""
from __future__ import annotations

from src.domain.geo import OfficialRegion
from src.domain.jobs import ProcessingJob


def build_cancelled_job(job: ProcessingJob, *, now_iso: str) -> ProcessingJob:
    """Return the cancelled job state for a rejected confirmation reply."""
    return job.model_copy(update={"status": "cancelled", "updated_at": now_iso})


def resolve_confirmed_region(
    *,
    resolved_regions: list[OfficialRegion],
    selected_region_id: str,
) -> OfficialRegion | None:
    """Return the authoritative region that matches the selected confirmation option."""
    return next(
        (region for region in resolved_regions if region.region_id == selected_region_id),
        resolved_regions[0] if resolved_regions else None,
    )


def build_queued_job(
    job: ProcessingJob,
    *,
    selected_region_name: str,
    selected_region_id: str,
    parcel_count: int,
    fragment_count: int,
    stage1_puzzle_fragment_count: int | None = None,
    now_iso: str,
) -> ProcessingJob:
    """Return the queued job state after a confirmed region is resolved."""
    return job.model_copy(
        update={
            "status": "queued",
            "selected_region_name": selected_region_name,
            "selected_region_id": selected_region_id,
            "parcel_count": parcel_count,
            "fragment_count": fragment_count,
            "stage1_puzzle_fragment_count": stage1_puzzle_fragment_count,
            "updated_at": now_iso,
        }
    )

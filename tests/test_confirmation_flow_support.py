from __future__ import annotations

from src.domain.geo import Coordinate, OfficialRegion, RegionBoundary
from src.domain.jobs import ProcessingJob
from src.services.geo_processing.confirmation_flow_support import build_cancelled_job, build_queued_job, resolve_confirmed_region


def _job() -> ProcessingJob:
    return ProcessingJob(
        job_id="geo-1",
        chat_id="5860759471",
        status="awaiting_confirmation",
        raw_user_input="/new_task Carrara",
        requested_regions=["Carrara"],
        confirmation_options=["Carrara"],
        confirmation_region_ids=["LOC123"],
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )


def _region(region_id: str = "LOC123") -> OfficialRegion:
    return OfficialRegion(
        region_id=region_id,
        official_name="Carrara",
        state="QLD",
        boundary=RegionBoundary(
            geometry_type="polygon",
            rings=[[Coordinate(longitude=153.36, latitude=-28.01)]],
            source_crs="EPSG:4326",
        ),
        source="qld_arcgis_locality_boundaries",
    )


def test_confirmation_support_builds_cancelled_and_queued_jobs() -> None:
    cancelled = build_cancelled_job(_job(), now_iso="2026-05-18T11:00:00+00:00")
    queued = build_queued_job(
        _job(),
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        parcel_count=2,
        fragment_count=3,
        now_iso="2026-05-18T11:00:00+00:00",
    )

    assert cancelled.status == "cancelled"
    assert queued.status == "queued"
    assert queued.parcel_count == 2
    assert queued.fragment_count == 3


def test_confirmation_support_resolves_selected_region_by_id_or_fallback() -> None:
    regions = [_region("LOC999"), _region("LOC123")]

    selected = resolve_confirmed_region(resolved_regions=regions, selected_region_id="LOC123")
    fallback = resolve_confirmed_region(resolved_regions=[_region("LOC999")], selected_region_id="LOC123")

    assert selected is not None
    assert selected.region_id == "LOC123"
    assert fallback is not None
    assert fallback.region_id == "LOC999"

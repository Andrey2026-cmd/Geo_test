import pytest

from src.domain.geo import CadastralParcel, Coordinate, ParcelGeometry
from src.services.geo_processing.spatial_planning import plan_region_chunk_map


class _FailingPlanningAgent:
    async def plan_region_chunks(self, **kwargs):
        raise AssertionError("region planning agent must not be called")

    async def plan_chunk_puzzle_fragments(self, **kwargs):
        raise AssertionError("not used")


class _FakeImageryProvider:
    async def fetch_frame(self, request):
        from src.domain.imagery import ImageryFrame

        return ImageryFrame(
            fragment_id=request.fragment_id,
            image_uri="https://example.com/region.jpg",
            provider="fake",
            content_type="image/jpeg",
            image_bytes=b"jpeg-bytes",
            width_px=request.width_px,
            height_px=request.height_px,
        )


@pytest.fixture(autouse=True)
def _stub_planning_image(monkeypatch):
    monkeypatch.setattr(
        "src.services.geo_processing.spatial_planning._render_planning_image",
        lambda **_kwargs: b"planning-bytes",
    )


def _parcel(parcel_id: str, longitude: float, latitude: float) -> CadastralParcel:
    return CadastralParcel(
        parcel_id=parcel_id,
        lot_plan=f"{parcel_id}-LP",
        region_id="LOC123",
        geometry=ParcelGeometry(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=longitude, latitude=latitude),
                Coordinate(longitude=longitude + 0.0002, latitude=latitude),
                Coordinate(longitude=longitude + 0.0002, latitude=latitude - 0.0002),
            ]],
            centroid=Coordinate(longitude=longitude + 0.0001, latitude=latitude - 0.0001),
            source_crs="EPSG:4326",
        ),
        source="test",
    )


@pytest.mark.asyncio
async def test_region_chunk_planning_uses_backend_only_chunking() -> None:
    chunk_map = await plan_region_chunk_map(
        region_id="LOC123",
        region_name="Carrara",
        parcels=[_parcel("parcel-1", 153.36, -28.01), _parcel("parcel-2", 153.361, -28.011)],
        imagery_provider=_FakeImageryProvider(),
        planning_agent=_FailingPlanningAgent(),
        job_id="job-1",
    )

    assert chunk_map.chunk_count == 1
    assert set(chunk_map.chunks[0].parcel_ids) == {"parcel-1", "parcel-2"}
    assert chunk_map.chunk_layout_version == "chunk_layout_v2_backend"


@pytest.mark.asyncio
async def test_region_chunk_planning_uses_backend_only_chunking_for_larger_inputs() -> None:
    chunk_map = await plan_region_chunk_map(
        region_id="LOC123",
        region_name="Carrara",
        parcels=[
            _parcel("parcel-1", 153.36, -28.01),
            _parcel("parcel-2", 153.361, -28.011),
            _parcel("parcel-3", 153.362, -28.012),
            _parcel("parcel-4", 153.363, -28.013),
        ],
        imagery_provider=_FakeImageryProvider(),
        planning_agent=_FailingPlanningAgent(),
        job_id="job-1",
    )

    assert chunk_map.chunk_count >= 1
    assert sorted(parcel_id for chunk in chunk_map.chunks for parcel_id in chunk.parcel_ids) == [
        "parcel-1",
        "parcel-2",
        "parcel-3",
        "parcel-4",
    ]


@pytest.mark.asyncio
async def test_region_chunk_planning_handles_very_large_region_without_ai() -> None:
    parcels = [_parcel(f"parcel-{index:04d}", 153.36 + (index * 0.00001), -28.01 - (index * 0.00001)) for index in range(1300)]

    chunk_map = await plan_region_chunk_map(
        region_id="LOC123",
        region_name="Labrador",
        parcels=parcels,
        imagery_provider=_FakeImageryProvider(),
        planning_agent=_FailingPlanningAgent(),
        job_id="job-1",
    )

    assert chunk_map.chunk_count >= 1
    assert chunk_map.total_parcel_count == 1300
    assert sorted(parcel_id for chunk in chunk_map.chunks for parcel_id in chunk.parcel_ids) == sorted(
        parcel.parcel_id for parcel in parcels
    )

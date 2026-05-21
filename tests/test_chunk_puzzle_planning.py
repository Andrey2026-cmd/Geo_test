import pytest

from src.domain.geo import CadastralParcel, ChunkPuzzlePlanningResult, Coordinate, ParcelGeometry, SpatialPlanningAssignment
from src.services.geo_processing.spatial_planning import plan_chunk_puzzle_fragments


class _FakeImageryProvider:
    async def fetch_frame(self, request):
        from src.domain.imagery import ImageryFrame

        return ImageryFrame(
            fragment_id=request.fragment_id,
            image_uri="https://example.com/chunk.jpg",
            provider="fake",
            content_type="image/jpeg",
            image_bytes=b"jpeg-bytes",
            width_px=request.width_px,
            height_px=request.height_px,
        )


class _ValidPlanningAgent:
    async def plan_chunk_puzzle_fragments(self, **kwargs):
        parcel_ids = [entry.parcel_id for entry in kwargs["parcel_catalog"]]
        return ChunkPuzzlePlanningResult(
            planning_mode="chunk_puzzle_planning",
            fragments=[
                SpatialPlanningAssignment(
                    group_id="puzzle_001",
                    assigned_parcel_ids=parcel_ids,
                    reason="Single compact block.",
                )
            ],
            unassigned_parcel_ids=[],
            warnings=[],
        )


class _UnassignedPlanningAgent:
    async def plan_chunk_puzzle_fragments(self, **kwargs):
        validation_errors = kwargs.get("validation_errors") or []
        if validation_errors:
            return ChunkPuzzlePlanningResult(
                planning_mode="chunk_puzzle_planning",
                fragments=[
                    SpatialPlanningAssignment(
                        group_id="puzzle_001",
                        assigned_parcel_ids=["parcel-1", "parcel-2"],
                        reason="Replanned to cover all parcels.",
                    )
                ],
                unassigned_parcel_ids=[],
                warnings=[],
            )
        return ChunkPuzzlePlanningResult(
            planning_mode="chunk_puzzle_planning",
            fragments=[
                SpatialPlanningAssignment(
                    group_id="puzzle_001",
                    assigned_parcel_ids=["parcel-1"],
                    reason="Main block.",
                )
            ],
            unassigned_parcel_ids=["parcel-2"],
            warnings=[],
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


@pytest.fixture(autouse=True)
def _stub_planning_image(monkeypatch):
    monkeypatch.setattr(
        "src.services.geo_processing.spatial_planning._render_planning_image",
        lambda **_kwargs: b"planning-bytes",
    )


@pytest.mark.asyncio
async def test_chunk_puzzle_planning_uses_ai_fragments_without_fallback(monkeypatch) -> None:
    fragments = await plan_chunk_puzzle_fragments(
        scope_id="LOC123-chunk-001",
        chunk_id="LOC123-chunk-001",
        region_name="Carrara",
        parcels=[_parcel("parcel-1", 153.36, -28.01), _parcel("parcel-2", 153.361, -28.011)],
        imagery_provider=_FakeImageryProvider(),
        planning_agent=_ValidPlanningAgent(),
        job_id="job-1",
    )

    assert len(fragments) == 1
    assert set(fragments[0].analysis_parcel_ids) == {"parcel-1", "parcel-2"}


@pytest.mark.asyncio
async def test_chunk_puzzle_planning_accepts_partial_ai_coverage_without_fallback(monkeypatch) -> None:
    fragments = await plan_chunk_puzzle_fragments(
        scope_id="LOC123-chunk-001",
        chunk_id="LOC123-chunk-001",
        region_name="Carrara",
        parcels=[_parcel("parcel-1", 153.36, -28.01), _parcel("parcel-2", 153.361, -28.011)],
        imagery_provider=_FakeImageryProvider(),
        planning_agent=_UnassignedPlanningAgent(),
        job_id="job-1",
    )

    assert len(fragments) == 1
    assert fragments[0].analysis_parcel_ids == ["parcel-1"]
    assert fragments[0].parcel_ids == ["parcel-1"]

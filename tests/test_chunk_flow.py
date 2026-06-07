import pytest

from src.domain.geo import CadastralParcel, Coordinate, OfficialRegion, ParcelGeometry, RegionBoundary, RegionChunk, RegionChunkMap
from src.domain.imagery import ImageryFrame
from src.domain.jobs import ProcessingJob
from src.services.geo_processing.chunk_flow import ensure_region_chunk_map, run_selected_chunks


class _FakeChunkMapRepository:
    def __init__(self) -> None:
        self.saved = None

    async def save_chunk_map(self, chunk_map) -> None:
        self.saved = chunk_map

    async def get_chunk_map(self, region_id: str):
        return self.saved


class _FakeImageryProvider:
    def __init__(self) -> None:
        self.requested_fragment_ids: list[str] = []

    async def fetch_frame(self, request):
        from src.domain.imagery import ImageryFrame

        self.requested_fragment_ids.append(request.fragment_id)
        return ImageryFrame(
            fragment_id=request.fragment_id,
            image_uri="https://example.com/chunk.jpg",
            provider="fake_imagery",
            content_type="image/jpeg",
            image_bytes=b"jpeg-bytes",
            width_px=request.width_px,
            height_px=request.height_px,
        )


class _FakeObjectStorage:
    def __init__(self) -> None:
        self.paths: list[str] = []
        self.objects: list[tuple[str, bytes, str]] = []

    async def store_bytes(self, path: str, content: bytes, content_type: str) -> str:
        self.paths.append(path)
        self.objects.append((path, content, content_type))
        return f"https://drive.google.com/{path}"


class _FakeChunkMapRenderer:
    async def render(self, chunk_map, frame, parcels_by_id):
        return b"chunk-map-bytes"


class _FakeImageAnnotator:
    async def annotate(self, frame, objects):
        return b"annotated-image-bytes"


class _FakeVisionAnalyzer:
    async def analyze(self, frame, fragment, *, analysis_stage: str):
        from src.domain.imagery import ImageZone, VisionFeature, VisionFinding

        return [
            VisionFinding(
                parcel_id=parcel_id,
                feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
                confidence=0.9,
                evidence_description="Pool appears green and unmanaged.",
                image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
            )
            for parcel_id in fragment.analysis_parcel_ids[:1]
        ]


class _FakeSpatialPlanningAgent:
    async def plan_region_chunks(
        self,
        *,
        image_bytes,
        image_mime_type,
        region_id,
        region_name,
        parcel_catalog,
        constraints,
        validation_errors=None,
    ):
        from src.domain.geo import RegionChunkPlanningResult, SpatialPlanningAssignment

        return RegionChunkPlanningResult(
            planning_mode="region_chunk_planning",
            chunks=[
                SpatialPlanningAssignment(
                    group_id="chunk_001",
                    assigned_parcel_ids=[entry.parcel_id for entry in parcel_catalog],
                    reason="Single compact cluster.",
                )
            ],
            unassigned_parcel_ids=[],
            warnings=[],
        )

    async def plan_chunk_puzzle_fragments(
        self,
        *,
        image_bytes,
        image_mime_type,
        chunk_id,
        region_name,
        parcel_catalog,
        constraints,
        validation_errors=None,
    ):
        from src.domain.geo import ChunkPuzzlePlanningResult, SpatialPlanningAssignment

        return ChunkPuzzlePlanningResult(
            planning_mode="chunk_puzzle_planning",
            fragments=[
                SpatialPlanningAssignment(
                    group_id="puzzle_001",
                    assigned_parcel_ids=[parcel_catalog[0].parcel_id],
                    reason="First local review group.",
                ),
                SpatialPlanningAssignment(
                    group_id="puzzle_002",
                    assigned_parcel_ids=[parcel_catalog[1].parcel_id],
                    reason="Second local review group.",
                )
            ],
            unassigned_parcel_ids=[],
            warnings=[],
        )


class _FakeScoringSettingsProvider:
    async def load_config(self):
        from src.domain.scoring import ScoringConfig, ScoringRule

        return ScoringConfig(
            rules=[ScoringRule(feature_key="green_pool", weight=30, minimum_confidence=0.7)],
            high_priority_threshold=50,
            medium_priority_threshold=20,
        )


class _FakeResultExportSettingsProvider:
    async def load_language(self) -> str:
        return "en"


class _FakeResultExporter:
    def __init__(self) -> None:
        self.chunk_review_rows = []
        self.selected_chunk_lot_plan_rows = []

    async def export_rows(self, rows):
        return None

    async def export_stage1_candidates(self, rows):
        return None

    async def append_stage1_candidates(self, rows):
        return list(range(1, len(rows) + 1))

    async def update_stage1_candidates(self, rows):
        return None

    async def export_stage2_reviews(self, rows):
        return None

    async def append_or_update_chunk_review_rows(self, rows):
        self.chunk_review_rows.extend(rows)

    async def append_or_update_fragment_review_rows(self, rows):
        return None

    async def append_or_update_parcel_review_rows(self, rows):
        return None

    async def append_or_update_selected_chunk_lot_plan_rows(self, rows):
        self.selected_chunk_lot_plan_rows.extend(rows)


def _parcel(parcel_id: str, longitude: float, latitude: float) -> CadastralParcel:
    return CadastralParcel(
        parcel_id=parcel_id,
        lot_plan="1RP100001",
        address_text=f"{parcel_id} Example Street, Nerang",
        region_id="LOC123",
        geometry=ParcelGeometry(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=longitude, latitude=latitude),
                Coordinate(longitude=longitude + 0.001, latitude=latitude),
                Coordinate(longitude=longitude + 0.001, latitude=latitude - 0.001),
            ]],
            centroid=Coordinate(longitude=longitude + 0.0005, latitude=latitude - 0.0005),
            source_crs="EPSG:4326",
        ),
        source="test",
    )


@pytest.mark.asyncio
async def test_run_selected_chunks_stores_exact_selected_chunk_image_before_stage_processing(monkeypatch):
    async def _store_cadastre_preview(*, job_id, fragment, chunk, parcels, imagery_provider, object_storage, frame=None):
        preview_frame = (frame or await imagery_provider.fetch_frame(request=type("Request", (), {
            "fragment_id": fragment.fragment_id,
            "bbox_min": fragment.bbox_min,
            "bbox_max": fragment.bbox_max,
            "width_px": fragment.target_width_px,
            "height_px": fragment.target_height_px,
        })())).model_copy(update={"image_bytes": b"cadastre-bytes", "content_type": "image/png"})
        return preview_frame, f"https://drive.google.com/jobs/{job_id}/selected_chunks/{chunk.region_name}_chunk {chunk.chunk_index}_cadastre.png"

    async def _store_chunk_preview(*, job_id, fragment, chunk, stage1_fragments, imagery_provider, object_storage, frame=None):
        preview_frame = (frame or await imagery_provider.fetch_frame(request=type("Request", (), {
            "fragment_id": fragment.fragment_id,
            "bbox_min": fragment.bbox_min,
            "bbox_max": fragment.bbox_max,
            "width_px": fragment.target_width_px,
            "height_px": fragment.target_height_px,
        })())).model_copy(update={"image_bytes": b"preview-bytes", "content_type": "image/png"})
        return preview_frame, f"https://drive.google.com/jobs/{job_id}/selected_chunks/{chunk.region_name}_chunk {chunk.chunk_index}.png"

    async def _store_planned_fragments_preview(*, job_id, fragment, chunk, fragments, imagery_provider, object_storage, frame=None):
        preview_frame = (frame or await imagery_provider.fetch_frame(request=type("Request", (), {
            "fragment_id": fragment.fragment_id,
            "bbox_min": fragment.bbox_min,
            "bbox_max": fragment.bbox_max,
            "width_px": fragment.target_width_px,
            "height_px": fragment.target_height_px,
        })())).model_copy(update={"image_bytes": b"planned-bytes", "content_type": "image/png"})
        return preview_frame, f"https://drive.google.com/jobs/{job_id}/selected_chunks/{chunk.region_name}_chunk {chunk.chunk_index}_planned_fragments.png"

    monkeypatch.setattr("src.services.geo_processing.chunk_flow.fetch_and_store_selected_chunk_cadastre_preview", _store_cadastre_preview)
    monkeypatch.setattr("src.services.geo_processing.chunk_flow.fetch_and_store_selected_chunk_preview", _store_chunk_preview)
    imagery_provider = _FakeImageryProvider()
    object_storage = _FakeObjectStorage()
    job = ProcessingJob(
        job_id="job-1",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Nerang chunk 1",
        requested_regions=["Nerang"],
        selected_region_name="Nerang",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )
    region = OfficialRegion(
        region_id="LOC123",
        official_name="Nerang",
        state="QLD",
        boundary=RegionBoundary(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=153.32, latitude=-28.00),
                Coordinate(longitude=153.33, latitude=-28.00),
                Coordinate(longitude=153.33, latitude=-28.01),
            ]],
            source_crs="EPSG:4326",
        ),
        source="test",
    )
    chunk_map = RegionChunkMap(
        region_id="LOC123",
        region_name="Nerang",
        chunk_layout_version="chunk_layout_v1",
        total_parcel_count=2,
        chunk_count=1,
        chunks=[
            RegionChunk(
                chunk_id="LOC123-chunk-001",
                chunk_index=1,
                region_id="LOC123",
                region_name="Nerang",
                parcel_ids=["parcel-1", "parcel-2"],
                parcel_count=2,
                bbox_min=Coordinate(longitude=153.32, latitude=-28.01),
                bbox_max=Coordinate(longitude=153.33, latitude=-28.00),
            )
        ],
    )

    updated_job, _ = await run_selected_chunks(
        job=job,
        region=region,
        parcels=[_parcel("parcel-1", 153.321, -28.001), _parcel("parcel-2", 153.325, -28.005)],
        selected_chunk_ids=[1],
        region_chunk_map_repository=_FakeChunkMapRepository(),
        chunk_map=chunk_map,
        imagery_provider=imagery_provider,
        image_annotator=_FakeImageAnnotator(),
        object_storage=object_storage,
        vision_analyzer=_FakeVisionAnalyzer(),
        scoring_settings_provider=_FakeScoringSettingsProvider(),
        result_export_settings_provider=_FakeResultExportSettingsProvider(),
        result_exporter=_FakeResultExporter(),
        task_repository=type("TaskRepo", (), {"save_job": staticmethod(lambda job: __import__("asyncio").sleep(0))})(),
        now_iso="2026-05-18T10:00:00+00:00",
    )

    assert updated_job.source_image_fragment_id == "LOC123-chunk-001"
    assert updated_job.source_image_link == "https://drive.google.com/jobs/job-1/selected_chunks/Nerang_chunk 1_cadastre.png"
    assert updated_job.stage1_planning_image_link is None
    assert updated_job.total_batches == 1
    assert updated_job.completed_batches == 1
    assert updated_job.failed_batch_index is None
    assert updated_job.batch_run_status == "completed"
    assert updated_job.stage1_total_parcel_count == 2
    assert updated_job.stage1_processed_parcel_count == 2
    assert updated_job.stage1_last_batch_parcel_count == 2
    assert updated_job.stage1_last_batch_candidate_count == 1
    assert imagery_provider.requested_fragment_ids[0] == "LOC123-chunk-001"
    assert all(not fragment_id.endswith("-planning") for fragment_id in imagery_provider.requested_fragment_ids)
    assert any("/03_Stage1_Candidates/" in path for path in object_storage.paths)


@pytest.mark.asyncio
async def test_ensure_region_chunk_map_rebuilds_when_persisted_drive_link_is_missing(monkeypatch):
    existing_chunk_map = RegionChunkMap(
        region_id="LOC123",
        region_name="Labrador",
        chunk_layout_version="chunk_layout_v2_backend",
        total_parcel_count=1,
        chunk_count=1,
        chunks=[
            RegionChunk(
                chunk_id="LOC123-chunk-001",
                chunk_index=1,
                region_id="LOC123",
                region_name="Labrador",
                parcel_ids=["parcel-1"],
                parcel_count=1,
                bbox_min=Coordinate(longitude=153.30, latitude=-28.00),
                bbox_max=Coordinate(longitude=153.31, latitude=-28.01),
            )
        ],
        map_image_link="https://drive.google.com/file/d/deleted/view",
    )

    class _RebuildRepo:
        def __init__(self) -> None:
            self.saved = None

        async def get_chunk_map(self, region_id: str):
            return existing_chunk_map

        async def save_chunk_map(self, chunk_map) -> None:
            self.saved = chunk_map

    class _RebuildChunkMapRenderer:
        async def render(self, chunk_map, frame, parcels_by_id):
            return b"chunk-map-bytes"

    async def _fake_plan_region_chunk_map(**_kwargs):
        return RegionChunkMap(
            region_id="LOC123",
            region_name="Labrador",
            chunk_layout_version="chunk_layout_v2_backend",
            total_parcel_count=1,
            chunk_count=1,
            chunks=existing_chunk_map.chunks,
            map_image_link=None,
        )

    async def _drive_link_is_live(_link: str) -> bool:
        return False

    monkeypatch.setattr("src.services.geo_processing.chunk_flow._drive_link_is_live", _drive_link_is_live)
    monkeypatch.setattr("src.services.geo_processing.chunk_flow.plan_region_chunk_map", _fake_plan_region_chunk_map)

    repo = _RebuildRepo()
    imagery_provider = _FakeImageryProvider()
    object_storage = _FakeObjectStorage()
    region = OfficialRegion(
        region_id="LOC123",
        official_name="Labrador",
        state="QLD",
        boundary=RegionBoundary(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=153.32, latitude=-28.00),
                Coordinate(longitude=153.33, latitude=-28.00),
                Coordinate(longitude=153.33, latitude=-28.01),
            ]],
            source_crs="EPSG:4326",
        ),
        source="test",
    )

    rebuilt = await ensure_region_chunk_map(
        job_id="job-1",
        region=region,
        parcels=[_parcel("parcel-1", 153.321, -28.001)],
        region_chunk_map_repository=repo,
        imagery_provider=imagery_provider,
        chunk_map_renderer=_RebuildChunkMapRenderer(),
        object_storage=object_storage,
        spatial_planning_agent=_FakeSpatialPlanningAgent(),
    )

    assert repo.saved is not None
    assert rebuilt.map_image_link == "https://drive.google.com/Labrador/01_Region_Chunks/Labrador_region_chunks.png"
    assert object_storage.paths == ["Labrador/01_Region_Chunks/Labrador_region_chunks.png"]


@pytest.mark.asyncio
async def test_run_selected_chunks_marks_job_failed_for_deterministic_planner_error(monkeypatch):
    def _raise_batch_builder(**_kwargs):
        raise ValueError("batch builder failed deterministically")

    monkeypatch.setattr(
        "src.services.geo_processing.chunk_flow.build_stage1_fragments",
        _raise_batch_builder,
    )
    async def _store_cadastre_preview(*, job_id, fragment, chunk, parcels, imagery_provider, object_storage, frame=None):
        preview_frame = (frame or await imagery_provider.fetch_frame(request=type("Request", (), {
            "fragment_id": fragment.fragment_id,
            "bbox_min": fragment.bbox_min,
            "bbox_max": fragment.bbox_max,
            "width_px": fragment.target_width_px,
            "height_px": fragment.target_height_px,
        })())).model_copy(update={"image_bytes": b"cadastre-bytes", "content_type": "image/png"})
        return preview_frame, f"https://drive.google.com/jobs/{job_id}/selected_chunks/{chunk.region_name}_chunk {chunk.chunk_index}_cadastre.png"

    async def _store_chunk_preview(*, job_id, fragment, chunk, stage1_fragments, imagery_provider, object_storage, frame=None):
        preview_frame = (frame or await imagery_provider.fetch_frame(request=type("Request", (), {
            "fragment_id": fragment.fragment_id,
            "bbox_min": fragment.bbox_min,
            "bbox_max": fragment.bbox_max,
            "width_px": fragment.target_width_px,
            "height_px": fragment.target_height_px,
        })())).model_copy(update={"image_bytes": b"preview-bytes", "content_type": "image/png"})
        return preview_frame, f"https://drive.google.com/jobs/{job_id}/selected_chunks/{chunk.region_name}_chunk {chunk.chunk_index}.png"

    async def _store_planned_fragments_preview(*, job_id, fragment, chunk, fragments, imagery_provider, object_storage, frame=None):
        preview_frame = (frame or await imagery_provider.fetch_frame(request=type("Request", (), {
            "fragment_id": fragment.fragment_id,
            "bbox_min": fragment.bbox_min,
            "bbox_max": fragment.bbox_max,
            "width_px": fragment.target_width_px,
            "height_px": fragment.target_height_px,
        })())).model_copy(update={"image_bytes": b"planned-bytes", "content_type": "image/png"})
        return preview_frame, f"https://drive.google.com/jobs/{job_id}/selected_chunks/{chunk.region_name}_chunk {chunk.chunk_index}_planned_fragments.png"

    monkeypatch.setattr("src.services.geo_processing.chunk_flow.fetch_and_store_selected_chunk_cadastre_preview", _store_cadastre_preview)
    monkeypatch.setattr("src.services.geo_processing.chunk_flow.fetch_and_store_selected_chunk_preview", _store_chunk_preview)
    imagery_provider = _FakeImageryProvider()
    object_storage = _FakeObjectStorage()
    repository = _FakeChunkMapRepository()
    job = ProcessingJob(
        job_id="job-1",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Nerang chunk 1",
        requested_regions=["Nerang"],
        selected_region_name="Nerang",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )
    region = OfficialRegion(
        region_id="LOC123",
        official_name="Nerang",
        state="QLD",
        boundary=RegionBoundary(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=153.32, latitude=-28.00),
                Coordinate(longitude=153.33, latitude=-28.00),
                Coordinate(longitude=153.33, latitude=-28.01),
            ]],
            source_crs="EPSG:4326",
        ),
        source="test",
    )
    chunk_map = RegionChunkMap(
        region_id="LOC123",
        region_name="Nerang",
        chunk_layout_version="chunk_layout_v1",
        total_parcel_count=2,
        chunk_count=1,
        chunks=[
            RegionChunk(
                chunk_id="LOC123-chunk-001",
                chunk_index=1,
                region_id="LOC123",
                region_name="Nerang",
                parcel_ids=["parcel-1", "parcel-2"],
                parcel_count=2,
                bbox_min=Coordinate(longitude=153.32, latitude=-28.01),
                bbox_max=Coordinate(longitude=153.33, latitude=-28.00),
            )
        ],
    )

    updated_job, updated_chunk_map = await run_selected_chunks(
        job=job,
        region=region,
        parcels=[_parcel("parcel-1", 153.321, -28.001), _parcel("parcel-2", 153.325, -28.005)],
        selected_chunk_ids=[1],
        region_chunk_map_repository=repository,
        chunk_map=chunk_map,
        imagery_provider=imagery_provider,
        image_annotator=_FakeImageAnnotator(),
        object_storage=object_storage,
        vision_analyzer=_FakeVisionAnalyzer(),
        scoring_settings_provider=_FakeScoringSettingsProvider(),
        result_export_settings_provider=_FakeResultExportSettingsProvider(),
        result_exporter=_FakeResultExporter(),
        task_repository=type("TaskRepo", (), {"save_job": staticmethod(lambda job: __import__("asyncio").sleep(0))})(),
        now_iso="2026-05-18T10:00:00+00:00",
    )

    assert updated_job.status == "failed"
    assert updated_job.errors[-1].code == "stage1_batch_builder_failed"
    assert updated_job.errors[-1].recoverable is False
    assert updated_chunk_map.chunks[0].status == "failed"
    assert repository.saved.chunks[0].status == "failed"
    assert object_storage.paths == []


@pytest.mark.asyncio
async def test_run_selected_chunks_continues_when_cadastre_preview_upload_fails(monkeypatch):
    async def _failing_cadastre_preview(**_kwargs):
        raise RuntimeError("403 Forbidden")

    monkeypatch.setattr(
        "src.services.geo_processing.chunk_flow.fetch_and_store_selected_chunk_cadastre_preview",
        _failing_cadastre_preview,
    )

    imagery_provider = _FakeImageryProvider()
    object_storage = _FakeObjectStorage()
    repository = _FakeChunkMapRepository()
    job = ProcessingJob(
        job_id="job-1",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Nerang chunk 1",
        requested_regions=["Nerang"],
        selected_region_name="Nerang",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )
    region = OfficialRegion(
        region_id="LOC123",
        official_name="Nerang",
        state="QLD",
        boundary=RegionBoundary(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=153.32, latitude=-28.00),
                Coordinate(longitude=153.33, latitude=-28.00),
                Coordinate(longitude=153.33, latitude=-28.01),
            ]],
            source_crs="EPSG:4326",
        ),
        source="test",
    )
    chunk_map = RegionChunkMap(
        region_id="LOC123",
        region_name="Nerang",
        chunk_layout_version="chunk_layout_v1",
        total_parcel_count=2,
        chunk_count=1,
        chunks=[
            RegionChunk(
                chunk_id="LOC123-chunk-001",
                chunk_index=1,
                region_id="LOC123",
                region_name="Nerang",
                parcel_ids=["parcel-1", "parcel-2"],
                parcel_count=2,
                bbox_min=Coordinate(longitude=153.32, latitude=-28.01),
                bbox_max=Coordinate(longitude=153.33, latitude=-28.00),
            )
        ],
    )

    updated_job, updated_chunk_map = await run_selected_chunks(
        job=job,
        region=region,
        parcels=[_parcel("parcel-1", 153.321, -28.001), _parcel("parcel-2", 153.325, -28.005)],
        selected_chunk_ids=[1],
        region_chunk_map_repository=repository,
        chunk_map=chunk_map,
        imagery_provider=imagery_provider,
        image_annotator=_FakeImageAnnotator(),
        object_storage=object_storage,
        vision_analyzer=_FakeVisionAnalyzer(),
        scoring_settings_provider=_FakeScoringSettingsProvider(),
        result_export_settings_provider=_FakeResultExportSettingsProvider(),
        result_exporter=_FakeResultExporter(),
        task_repository=type("TaskRepo", (), {"save_job": staticmethod(lambda job: __import__("asyncio").sleep(0))})(),
        now_iso="2026-05-18T10:00:00+00:00",
    )

    assert updated_job.status == "partial"
    assert updated_job.source_image_fragment_id == "LOC123-chunk-001"
    assert updated_job.source_image_link is None
    assert updated_job.errors[-1].code == "selected_chunk_preview_upload_failed"
    assert updated_job.errors[-1].recoverable is True
    assert updated_chunk_map.chunks[0].status == "partial"
    assert repository.saved.chunks[0].status == "partial"
    assert any("/03_Stage1_Candidates/" in path for path in object_storage.paths)

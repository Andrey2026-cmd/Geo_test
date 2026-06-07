import pytest

from src.domain.geo import CadastralParcel, Coordinate, MapFragment, ParcelGeometry
from src.domain.jobs import ProcessingJob
from src.services.geo_processing.two_stage_region_pipeline import WholeChunkBatchFailure, run_two_stage_region_pipeline


class _FakeImageryProvider:
    async def fetch_frame(self, request):
        from src.domain.imagery import ImageryFrame

        return ImageryFrame(
            fragment_id=request.fragment_id,
            image_uri="https://example.com/source.jpg",
            provider="fake_imagery",
            content_type="image/jpeg",
            image_bytes=b"jpeg-bytes",
            width_px=request.width_px,
            height_px=request.height_px,
        )


class _FakeObjectStorage:
    def __init__(self) -> None:
        self.paths: list[str] = []

    async def store_bytes(self, path: str, content: bytes, content_type: str) -> str:
        self.paths.append(path)
        return f"https://drive.google.com/{path}"


class _FailingObjectStorage:
    def __init__(self, *, message: str = "drive upload timed out") -> None:
        self.message = message

    async def store_bytes(self, path: str, content: bytes, content_type: str) -> str:
        raise RuntimeError(self.message)


class _FakeImageAnnotator:
    async def annotate(self, frame, objects):
        return b"annotated-image-bytes"


class _FakeVisionAnalyzer:
    def __init__(self) -> None:
        self.call_count = 0

    async def analyze(self, frame, fragment, *, analysis_stage: str):
        self.call_count += 1
        from src.domain.imagery import ImageZone, VisionFeature, VisionFinding

        findings = []
        for parcel_id in fragment.analysis_parcel_ids[:1]:
            findings.append(
                VisionFinding(
                    parcel_id=parcel_id,
                    feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
                    confidence=0.9,
                    evidence_description="Pool appears green and unmanaged.",
                    image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
                )
            )
        return findings


class _FakeOneBatchCandidateAnalyzer:
    def __init__(self, *, candidate_fragment_ids: set[str]) -> None:
        self.candidate_fragment_ids = candidate_fragment_ids
        self.stage2_parcel_ids: list[str] = []

    async def analyze(self, frame, fragment, *, analysis_stage: str):
        from src.domain.imagery import ImageZone, VisionFeature, VisionFinding

        if analysis_stage == "stage2_detailed_review":
            self.stage2_parcel_ids.extend(fragment.analysis_parcel_ids)
            return [
                VisionFinding(
                    parcel_id=parcel_id,
                    feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
                    confidence=0.9,
                    evidence_description="Pool appears green and unmanaged.",
                    image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
                )
                for parcel_id in fragment.analysis_parcel_ids
            ]
        if fragment.fragment_id not in self.candidate_fragment_ids:
            return []
        return [
            VisionFinding(
                parcel_id=fragment.analysis_parcel_ids[0],
                feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
                confidence=0.9,
                evidence_description="Pool appears green and unmanaged.",
                image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
            )
        ]


class _FakeNoCandidateVisionAnalyzer:
    async def analyze(self, frame, fragment, *, analysis_stage: str):
        return []


class _FailFastVisionAnalyzer:
    def __init__(self) -> None:
        self.call_count = 0

    async def analyze(self, frame, fragment, *, analysis_stage: str):
        self.call_count += 1
        raise ValueError("could not convert string to float: '0,75'")


class _RecoverableStage1FailureVisionAnalyzer:
    async def analyze(self, frame, fragment, *, analysis_stage: str):
        if analysis_stage == "stage1_screening":
            raise RuntimeError("temporary gemini failure")
        return []


class _FailOnBatchTwoOnceVisionAnalyzer:
    def __init__(self, *, failed_fragment_id: str) -> None:
        self.failed_fragment_id = failed_fragment_id
        self.failed_once = False
        self.stage1_fragment_ids: list[str] = []

    async def analyze(self, frame, fragment, *, analysis_stage: str):
        if analysis_stage == "stage1_screening":
            self.stage1_fragment_ids.append(fragment.fragment_id)
            if fragment.fragment_id == self.failed_fragment_id and not self.failed_once:
                self.failed_once = True
                raise ValueError("could not convert string to float: '0,75'")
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
        self.stage1_rows = []
        self.stage2_rows = []
        self.chunk_review_rows = []
        self.selected_chunk_lot_plan_rows = []

    async def export_rows(self, rows):
        return None

    async def export_stage1_candidates(self, rows):
        self.stage1_rows.extend(rows)

    async def append_stage1_candidates(self, rows):
        start = len(self.stage1_rows) + 1
        self.stage1_rows.extend(rows)
        return list(range(start, start + len(rows)))

    async def update_stage1_candidates(self, rows):
        for row in rows:
            if row.sheet_row_number is None:
                continue
            index = row.sheet_row_number - 1
            if 0 <= index < len(self.stage1_rows):
                self.stage1_rows[index] = row

    async def export_stage2_reviews(self, rows):
        self.stage2_rows.extend(rows)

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
        address_text=f"{parcel_id} Example Street, Carrara",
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


def _many_parcels(count: int) -> list[CadastralParcel]:
    return [_parcel(f"parcel-{index:03d}", 153.30 + (index * 0.001), -28.00 - (index * 0.001)) for index in range(count)]


def _stage1_fragments(parcels: list[CadastralParcel]) -> list[MapFragment]:
    fragments: list[MapFragment] = []
    for index, parcel in enumerate(parcels, start=1):
        fragments.append(
            MapFragment(
                fragment_id=f"LOC123-fragment-{index:03d}",
                region_id="LOC123",
                parcel_ids=[parcel.parcel_id],
                analysis_parcel_ids=[parcel.parcel_id],
                deferred_parcel_ids=[],
                bbox_min=Coordinate(longitude=parcel.geometry.centroid.longitude - 0.002, latitude=parcel.geometry.centroid.latitude - 0.002),
                bbox_max=Coordinate(longitude=parcel.geometry.centroid.longitude + 0.002, latitude=parcel.geometry.centroid.latitude + 0.002),
                target_width_px=1600,
                target_height_px=1600,
            )
        )
    return fragments


@pytest.mark.asyncio
async def test_two_stage_region_pipeline_exports_candidate_and_detailed_review_rows():
    exporter = _FakeResultExporter()
    object_storage = _FakeObjectStorage()
    job = ProcessingJob(
        job_id="job-1",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Carrara",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )

    updated_job = await run_two_stage_region_pipeline(
        job=job,
        region_name="Carrara",
        parcels=[
            _parcel("parcel-1", 153.36, -28.01),
            _parcel("parcel-2", 153.362, -28.012),
        ],
        imagery_provider=_FakeImageryProvider(),
        image_annotator=_FakeImageAnnotator(),
        object_storage=object_storage,
        vision_analyzer=_FakeVisionAnalyzer(),
        scoring_settings_provider=_FakeScoringSettingsProvider(),
        result_export_settings_provider=_FakeResultExportSettingsProvider(),
        result_exporter=exporter,
        stage1_fragments=_stage1_fragments([_parcel("parcel-1", 153.36, -28.01), _parcel("parcel-2", 153.362, -28.012)]),
        now_iso="2026-05-18T10:00:00+00:00",
    )

    assert updated_job.stage1_candidate_count == 2
    assert updated_job.stage2_review_count == 2
    assert updated_job.stage1_sheet_exported is True
    assert updated_job.stage2_sheet_exported is True
    assert len(exporter.stage1_rows) == 2
    assert len(exporter.stage2_rows) == 2
    assert len(exporter.chunk_review_rows) == 2
    assert all(row.screening_image_status == "uploaded" for row in exporter.stage1_rows)
    assert all(row.screening_image_link for row in exporter.stage1_rows)
    assert all(row.screening_image_link for row in exporter.stage2_rows)
    screening_paths = [path for path in object_storage.paths if "/03_Stage1_Candidates/" in path]
    unique_screening_links = {row.screening_image_link for row in exporter.stage1_rows if row.screening_image_link}
    assert len(screening_paths) == len(unique_screening_links)
    assert len(screening_paths) <= len(exporter.stage1_rows)


@pytest.mark.asyncio
async def test_two_stage_region_pipeline_fails_fast_on_localized_float_parse_error():
    exporter = _FakeResultExporter()
    object_storage = _FakeObjectStorage()
    analyzer = _FailFastVisionAnalyzer()
    job = ProcessingJob(
        job_id="job-1",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Carrara",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )

    with pytest.raises(WholeChunkBatchFailure, match="could not convert string to float"):
        await run_two_stage_region_pipeline(
            job=job,
            region_name="Carrara",
            parcels=_many_parcels(30),
            imagery_provider=_FakeImageryProvider(),
            image_annotator=_FakeImageAnnotator(),
            object_storage=object_storage,
            vision_analyzer=analyzer,
            scoring_settings_provider=_FakeScoringSettingsProvider(),
            result_export_settings_provider=_FakeResultExportSettingsProvider(),
            result_exporter=exporter,
            stage1_fragments=_stage1_fragments(_many_parcels(30)),
            now_iso="2026-05-18T10:00:00+00:00",
        )

    assert analyzer.call_count == 1


@pytest.mark.asyncio
async def test_two_stage_region_pipeline_reports_batch_progress_after_each_batch():
    exporter = _FakeResultExporter()
    progress_updates: list[ProcessingJob] = []
    parcels = _many_parcels(30)

    async def _capture(job_update: ProcessingJob) -> None:
        progress_updates.append(job_update)

    job = ProcessingJob(
        job_id="job-30",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Carrara",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )

    updated_job = await run_two_stage_region_pipeline(
        job=job,
        region_name="Carrara",
        parcels=parcels,
        imagery_provider=_FakeImageryProvider(),
        image_annotator=_FakeImageAnnotator(),
        object_storage=_FakeObjectStorage(),
        vision_analyzer=_FakeVisionAnalyzer(),
        scoring_settings_provider=_FakeScoringSettingsProvider(),
        result_export_settings_provider=_FakeResultExportSettingsProvider(),
        result_exporter=exporter,
        stage1_fragments=_stage1_fragments(parcels),
        progress_callback=_capture,
        now_iso="2026-05-18T10:00:00+00:00",
    )

    assert len(progress_updates) == 30
    assert progress_updates[0].completed_batches == 1
    assert progress_updates[0].last_completed_fragment_index == 1
    assert progress_updates[0].batch_run_status == "running"
    assert progress_updates[-1].completed_batches == 30
    assert progress_updates[-1].batch_run_status == "completed"
    assert updated_job.total_batches == 30
    assert updated_job.completed_batches == 30
    assert updated_job.last_completed_fragment_index == 30


@pytest.mark.asyncio
async def test_two_stage_region_pipeline_skips_stage2_when_batch_has_no_candidates(caplog):
    caplog.set_level("INFO")
    exporter = _FakeResultExporter()
    progress_updates: list[ProcessingJob] = []
    parcels = _many_parcels(2)

    async def _capture(job_update: ProcessingJob) -> None:
        progress_updates.append(job_update)

    job = ProcessingJob(
        job_id="job-no-candidates",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Carrara",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )

    updated_job = await run_two_stage_region_pipeline(
        job=job,
        region_name="Carrara",
        parcels=parcels,
        imagery_provider=_FakeImageryProvider(),
        image_annotator=_FakeImageAnnotator(),
        object_storage=_FakeObjectStorage(),
        vision_analyzer=_FakeNoCandidateVisionAnalyzer(),
        scoring_settings_provider=_FakeScoringSettingsProvider(),
        result_export_settings_provider=_FakeResultExportSettingsProvider(),
        result_exporter=exporter,
        stage1_fragments=_stage1_fragments(parcels),
        progress_callback=_capture,
        now_iso="2026-05-18T10:00:00+00:00",
    )

    assert updated_job.status == "completed"
    assert updated_job.stage1_candidate_count == 0
    assert updated_job.stage2_review_count == 0
    assert len(exporter.stage2_rows) == 0
    assert any(record.message == "WHOLE_CHUNK_BATCH_STAGE2_SKIPPED_NO_CANDIDATES" for record in caplog.records)
    assert progress_updates[0].batch_run_status == "skipped_no_candidates"


@pytest.mark.asyncio
async def test_two_stage_region_pipeline_does_not_mask_stage1_failure_as_no_candidates(caplog):
    caplog.set_level("INFO")
    exporter = _FakeResultExporter()
    progress_updates: list[ProcessingJob] = []
    parcels = _many_parcels(2)

    async def _capture(job_update: ProcessingJob) -> None:
        progress_updates.append(job_update)

    job = ProcessingJob(
        job_id="job-stage1-partial",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Carrara",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )

    updated_job = await run_two_stage_region_pipeline(
        job=job,
        region_name="Carrara",
        parcels=parcels,
        imagery_provider=_FakeImageryProvider(),
        image_annotator=_FakeImageAnnotator(),
        object_storage=_FakeObjectStorage(),
        vision_analyzer=_RecoverableStage1FailureVisionAnalyzer(),
        scoring_settings_provider=_FakeScoringSettingsProvider(),
        result_export_settings_provider=_FakeResultExportSettingsProvider(),
        result_exporter=exporter,
        stage1_fragments=_stage1_fragments(parcels),
        progress_callback=_capture,
        now_iso="2026-05-18T10:00:00+00:00",
    )

    assert updated_job.status == "partial"
    assert updated_job.batch_run_status == "partial"
    assert progress_updates[0].batch_run_status == "stage1_failed"
    assert any(record.message == "WHOLE_CHUNK_BATCH_STAGE2_SKIPPED_STAGE1_FAILED" for record in caplog.records)
    assert not any(record.message == "WHOLE_CHUNK_BATCH_STAGE2_SKIPPED_NO_CANDIDATES" for record in caplog.records)


@pytest.mark.asyncio
async def test_two_stage_region_pipeline_marks_job_partial_when_stage1_upload_fails():
    exporter = _FakeResultExporter()
    job = ProcessingJob(
        job_id="job-upload-failure",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Carrara",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )

    updated_job = await run_two_stage_region_pipeline(
        job=job,
        region_name="Carrara",
        parcels=[_parcel("parcel-1", 153.36, -28.01)],
        imagery_provider=_FakeImageryProvider(),
        image_annotator=_FakeImageAnnotator(),
        object_storage=_FailingObjectStorage(),
        vision_analyzer=_FakeVisionAnalyzer(),
        scoring_settings_provider=_FakeScoringSettingsProvider(),
        result_export_settings_provider=_FakeResultExportSettingsProvider(),
        result_exporter=exporter,
        stage1_fragments=_stage1_fragments([_parcel("parcel-1", 153.36, -28.01)]),
        now_iso="2026-05-18T10:00:00+00:00",
    )

    assert updated_job.status == "partial"
    assert updated_job.batch_run_status == "partial"
    assert updated_job.errors
    assert updated_job.errors[-1].code == "stage1_screening_image_upload_failed"
    assert "drive upload timed out" in updated_job.errors[-1].message
    assert len(exporter.stage1_rows) == 1
    assert exporter.stage1_rows[0].screening_image_status == "failed"
    assert exporter.stage1_rows[0].screening_image_error == "drive upload timed out"


@pytest.mark.asyncio
async def test_two_stage_region_pipeline_stage2_receives_only_batch_candidates():
    exporter = _FakeResultExporter()
    object_storage = _FakeObjectStorage()
    parcels = _many_parcels(3)
    analyzer = _FakeOneBatchCandidateAnalyzer(candidate_fragment_ids={"LOC123-fragment-002"})
    job = ProcessingJob(
        job_id="job-handoff",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Carrara",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )

    updated_job = await run_two_stage_region_pipeline(
        job=job,
        region_name="Carrara",
        parcels=parcels,
        imagery_provider=_FakeImageryProvider(),
        image_annotator=_FakeImageAnnotator(),
        object_storage=object_storage,
        vision_analyzer=analyzer,
        scoring_settings_provider=_FakeScoringSettingsProvider(),
        result_export_settings_provider=_FakeResultExportSettingsProvider(),
        result_exporter=exporter,
        stage1_fragments=_stage1_fragments(parcels),
        now_iso="2026-05-18T10:00:00+00:00",
    )

    assert updated_job.stage1_candidate_count == 1
    assert updated_job.stage2_review_count == 1
    assert analyzer.stage2_parcel_ids == [exporter.stage1_rows[0].parcel_id]
    assert len(exporter.stage2_rows) == 1
    assert exporter.stage2_rows[0].parcel_id == exporter.stage1_rows[0].parcel_id
    assert any("/03_Stage1_Candidates/" in path for path in object_storage.paths)
    assert any("/04_Stage2_Processed/" in path for path in object_storage.paths)


@pytest.mark.asyncio
async def test_two_stage_region_pipeline_resumes_from_failed_batch_only():
    exporter = _FakeResultExporter()
    object_storage = _FakeObjectStorage()
    analyzer = _FailOnBatchTwoOnceVisionAnalyzer(failed_fragment_id="LOC123-fragment-025")
    parcels = _many_parcels(30)
    job = ProcessingJob(
        job_id="job-resume",
        chat_id="chat-1",
        status="queued",
        raw_user_input="/new_task Carrara",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )

    with pytest.raises(WholeChunkBatchFailure) as exc_info:
        await run_two_stage_region_pipeline(
            job=job,
            region_name="Carrara",
            parcels=parcels,
            imagery_provider=_FakeImageryProvider(),
            image_annotator=_FakeImageAnnotator(),
            object_storage=object_storage,
            vision_analyzer=analyzer,
            scoring_settings_provider=_FakeScoringSettingsProvider(),
            result_export_settings_provider=_FakeResultExportSettingsProvider(),
            result_exporter=exporter,
            stage1_fragments=_stage1_fragments(parcels),
            now_iso="2026-05-18T10:00:00+00:00",
        )

    failed_job = exc_info.value.job
    assert failed_job.failed_batch_index == 25
    assert failed_job.completed_batches == 24

    resumed_job = await run_two_stage_region_pipeline(
        job=failed_job,
        region_name="Carrara",
        parcels=parcels,
        imagery_provider=_FakeImageryProvider(),
        image_annotator=_FakeImageAnnotator(),
        object_storage=object_storage,
        vision_analyzer=analyzer,
        scoring_settings_provider=_FakeScoringSettingsProvider(),
        result_export_settings_provider=_FakeResultExportSettingsProvider(),
        result_exporter=exporter,
        stage1_fragments=_stage1_fragments(parcels),
        resume_from_batch_index=25,
        now_iso="2026-05-18T10:00:00+00:00",
    )

    assert resumed_job.status == "completed"
    assert resumed_job.completed_batches == 30
    assert resumed_job.stage1_candidate_count == 30
    assert analyzer.stage1_fragment_ids.count("LOC123-fragment-001") == 1
    assert analyzer.stage1_fragment_ids.count("LOC123-fragment-024") == 1
    assert analyzer.stage1_fragment_ids.count("LOC123-fragment-025") == 2
    assert analyzer.stage1_fragment_ids.count("LOC123-fragment-030") == 1

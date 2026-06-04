import pytest

from src.domain.geo import (
    CadastralParcel,
    Coordinate,
    GeoIntakeInterpretation,
    OfficialRegion,
    ParcelGeometry,
    ParcelLookupMatch,
    RegionBoundary,
    RegionCandidate,
    RegionChunk,
    RegionChunkMap,
)
from src.domain.jobs import ProcessingJob
from src.services.geo_processing.ingress_orchestrator import GeoIngressOrchestrator


class _FakeClock:
    def now_iso(self) -> str:
        return "2026-05-18T10:00:00+00:00"


class _FakeMessenger:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str, dict[str, object] | None]] = []
        self.should_fail = False

    async def send_message(self, chat_id: str, text: str, *, reply_markup: dict[str, object] | None = None) -> None:
        if self.should_fail:
            raise RuntimeError("telegram send failed")
        self.messages.append((chat_id, text, reply_markup))


class _FakeTaskRepository:
    def __init__(self) -> None:
        self.jobs: dict[str, ProcessingJob] = {}

    async def save_job(self, job: ProcessingJob) -> None:
        self.jobs[job.job_id] = job

    async def get_job(self, job_id: str):
        return self.jobs.get(job_id)

    async def find_latest_job_for_chat(self, chat_id: str):
        matches = [job for job in self.jobs.values() if job.chat_id == chat_id]
        if not matches:
            return None
        matches.sort(key=lambda item: item.updated_at, reverse=True)
        return matches[0]


class _FakeRegionChunkMapRepository:
    def __init__(self) -> None:
        self.chunk_maps: dict[str, RegionChunkMap] = {}

    async def save_chunk_map(self, chunk_map: RegionChunkMap) -> None:
        self.chunk_maps[chunk_map.region_id] = chunk_map

    async def get_chunk_map(self, region_id: str) -> RegionChunkMap | None:
        return self.chunk_maps.get(region_id)


class _FakeGeoIntakeAgent:
    def __init__(
        self,
        candidates: list[RegionCandidate] | None = None,
        *,
        intent: str = "show_chunk_map",
        needs_clarification: bool = False,
        confirmation_text: str = "Clarification required.",
    ) -> None:
        self._candidates = candidates or [
            RegionCandidate(
                display_name="Carrara",
                official_name="Carrara",
                state="QLD",
                confidence=0.92,
                source="fake_intake",
            )
        ]
        self._intent = intent
        self._needs_clarification = needs_clarification
        self._confirmation_text = confirmation_text

    async def interpret(self, raw_text: str) -> GeoIntakeInterpretation:
        lowered = raw_text.strip().lower()
        if lowered in {"/start", "start"}:
            return GeoIntakeInterpretation(
                intent="start",
                raw_text=raw_text,
                region_candidates=[],
                confirmation_text="start",
            )
        if lowered in {"/help", "help"}:
            return GeoIntakeInterpretation(
                intent="help",
                raw_text=raw_text,
                region_candidates=[],
                confirmation_text="help",
            )
        if "status" in lowered:
            return GeoIntakeInterpretation(
                intent="show_status",
                raw_text=raw_text,
                region_candidates=self._candidates if "carrara" in lowered else [],
                confirmation_text="status",
            )
        if "result" in lowered:
            return GeoIntakeInterpretation(
                intent="show_result",
                raw_text=raw_text,
                region_candidates=[],
                confirmation_text="result",
            )
        chunk_ids: list[int] = []
        if "chunk 1" in lowered or "1 чанк" in lowered:
            chunk_ids.append(1)
        if "chunk 2" in lowered or "2 чанк" in lowered:
            chunk_ids.append(2)
        if "chunk 3" in lowered or "3 чанк" in lowered:
            chunk_ids.append(3)
        selection_mode = None
        selected_fragment_index = None
        selected_parcel_query = None
        if "whole chunk" in lowered or "full chunk" in lowered or "весь чанк" in lowered:
            selection_mode = "whole_chunk"
        elif "fragment" in lowered or "фрагмент" in lowered:
            selection_mode = "ai_fragment"
            for token in lowered.split():
                if token.isdigit() and int(token) > 0:
                    selected_fragment_index = int(token)
                    break
        elif "parcel" in lowered or "участок" in lowered or "address" in lowered or "адрес" in lowered:
            selection_mode = "cadastral_parcel"
            selected_parcel_query = raw_text.strip()
        return GeoIntakeInterpretation(
            intent=self._intent if "chunk" not in lowered else "run_chunks",
            raw_text=raw_text,
            region_candidates=self._candidates,
            chunk_ids=chunk_ids,
            selection_mode=selection_mode,
            selected_fragment_index=selected_fragment_index,
            selected_parcel_query=selected_parcel_query,
            needs_clarification=self._needs_clarification,
            confirmation_text=self._confirmation_text,
        )


class _FailingGeoIntakeAgent(_FakeGeoIntakeAgent):
    async def interpret(self, raw_text: str) -> GeoIntakeInterpretation:
        raise ValueError("timeout: gemini structured provider unavailable")


def _build_region(region_id: str, name: str, lon: float) -> OfficialRegion:
    return OfficialRegion(
        region_id=region_id,
        official_name=name,
        state="QLD",
        boundary=RegionBoundary(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=lon, latitude=-28.01),
                Coordinate(longitude=lon + 0.01, latitude=-28.01),
                Coordinate(longitude=lon + 0.01, latitude=-28.02),
            ]],
            source_crs="EPSG:4326",
        ),
        source="fake_region_resolver",
    )


class _FakeRegionResolver:
    def __init__(self, regions: list[OfficialRegion] | None = None) -> None:
        self._regions = regions or [_build_region("LOC123", "Carrara", 153.36)]

    async def resolve(self, candidate_name: str) -> list[OfficialRegion]:
        return self._regions


class _FakeParcelProvider:
    def __init__(self, parcels: list[CadastralParcel] | None = None) -> None:
        self._parcels = parcels or [
            CadastralParcel(
                parcel_id="parcel-001",
                lot_plan="1RP100001",
                address_text="12 Riverwalk Drive, Carrara",
                region_id="LOC123",
                geometry=ParcelGeometry(
                    geometry_type="polygon",
                    rings=[[
                        Coordinate(longitude=153.36, latitude=-28.01),
                        Coordinate(longitude=153.361, latitude=-28.01),
                        Coordinate(longitude=153.361, latitude=-28.011),
                    ]],
                    centroid=Coordinate(longitude=153.3605, latitude=-28.0105),
                    source_crs="EPSG:4326",
                ),
                source="fake_parcel_provider",
            ),
            CadastralParcel(
                parcel_id="parcel-002",
                lot_plan="2RP100001",
                address_text="14 Riverwalk Drive, Carrara",
                region_id="LOC123",
                geometry=ParcelGeometry(
                    geometry_type="polygon",
                    rings=[[
                        Coordinate(longitude=153.362, latitude=-28.012),
                        Coordinate(longitude=153.363, latitude=-28.012),
                        Coordinate(longitude=153.363, latitude=-28.013),
                    ]],
                    centroid=Coordinate(longitude=153.3625, latitude=-28.0125),
                    source_crs="EPSG:4326",
                ),
                source="fake_parcel_provider",
            ),
        ]

    async def fetch_parcels(self, region: OfficialRegion) -> list[CadastralParcel]:
        return self._parcels

    async def lookup_parcels(self, query: str) -> list[ParcelLookupMatch]:
        normalized = " ".join(str(query or "").strip().split()).lower()
        matches: list[ParcelLookupMatch] = []
        for parcel in self._parcels:
            address_text = str(parcel.address_text or "").strip().lower()
            lot_plan = str(parcel.lot_plan or "").strip().lower()
            parcel_id = str(parcel.parcel_id).strip().lower()
            if normalized in {parcel_id, lot_plan} or (address_text and normalized in address_text):
                matches.append(ParcelLookupMatch(parcel=parcel, region_name="Carrara"))
        return matches

    async def get_parcel_by_id(self, parcel_id: str) -> ParcelLookupMatch | None:
        for parcel in self._parcels:
            if parcel.parcel_id == parcel_id:
                return ParcelLookupMatch(parcel=parcel, region_name="Carrara")
        return None


class _FailingParcelProvider(_FakeParcelProvider):
    async def fetch_parcels(self, region: OfficialRegion) -> list[CadastralParcel]:
        raise ValueError("qld_arcgis_parcel_query_failed: 400 Failed to execute query.")


class _FakeImageryProvider:
    def __init__(self, *, should_fail: bool = False) -> None:
        self.should_fail = should_fail

    async def fetch_frame(self, request):
        if self.should_fail:
            raise RuntimeError("imagery fetch failed")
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
    def __init__(self, *, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.stored: list[tuple[str, bytes, str]] = []

    async def store_bytes(self, path: str, content: bytes, content_type: str) -> str:
        if self.should_fail:
            raise RuntimeError("drive upload failed")
        self.stored.append((path, content, content_type))
        return f"https://drive.google.com/file/d/{len(self.stored)}/view"


class _FakeImageAnnotator:
    async def annotate(self, frame, objects):
        return b"annotated-jpeg-bytes"


class _FakeChunkMapRenderer:
    async def render(self, chunk_map: RegionChunkMap, frame, parcels_by_id) -> bytes:
        return b"png-bytes"


class _FakeVisionAnalyzer:
    async def analyze(self, frame, fragment, *, analysis_stage: str):
        from src.domain.imagery import ImageZone, VisionFeature, VisionFinding

        return [
            VisionFinding(
                parcel_id=parcel_id,
                feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
                confidence=0.82,
                evidence_description="Pool appears green.",
                image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
            )
            for parcel_id in fragment.analysis_parcel_ids
        ]


class _FakeEmptyVisionAnalyzer:
    async def analyze(self, frame, fragment, *, analysis_stage: str):
        return []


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
                    reason="Single compact region cluster.",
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
                    assigned_parcel_ids=[entry.parcel_id for entry in parcel_catalog],
                    reason="Single compact chunk review group.",
                )
            ],
            unassigned_parcel_ids=[],
            warnings=[],
        )


@pytest.fixture(autouse=True)
def _stub_preview_renderers(monkeypatch):
    from src.domain.imagery import ImageryFrame

    async def _fake_preview(*args, **kwargs):
        fragment = kwargs.get("fragment")
        fragment_id = getattr(fragment, "fragment_id", "preview")
        return (
            ImageryFrame(
                fragment_id=str(fragment_id),
                image_uri="https://example.com/preview.jpg",
                provider="fake_preview",
                content_type="image/jpeg",
                image_bytes=b"jpeg-bytes",
                width_px=1800,
                height_px=1200,
            ),
            f"https://example.com/{fragment_id}.jpg",
        )

    async def _fake_fragment_preview(*args, **kwargs):
        fragment = kwargs.get("fragment")
        fragment_id = getattr(fragment, "fragment_id", "fragment")
        artifact_name = kwargs.get("artifact_name") or f"{fragment_id}.jpg"
        return (
            ImageryFrame(
                fragment_id=str(fragment_id),
                image_uri="https://example.com/fragment.jpg",
                provider="fake_preview",
                content_type="image/jpeg",
                image_bytes=b"jpeg-bytes",
                width_px=1800,
                height_px=1200,
            ),
            f"https://example.com/{artifact_name}",
        )

    monkeypatch.setattr(
        "src.services.geo_processing.chunk_flow.fetch_and_store_selected_chunk_cadastre_preview",
        _fake_preview,
    )
    monkeypatch.setattr(
        "src.services.geo_processing.chunk_flow.fetch_and_store_selected_chunk_preview",
        _fake_preview,
    )
    monkeypatch.setattr(
        "src.services.geo_processing.chunk_mode_flow.fetch_and_store_selected_chunk_cadastre_preview",
        _fake_preview,
    )
    monkeypatch.setattr(
        "src.services.geo_processing.direct_review_pipeline.fetch_fragment_frame",
        lambda **kwargs: __import__("asyncio").sleep(
            0,
            result=ImageryFrame(
                fragment_id=str(kwargs["fragment"].fragment_id),
                image_uri="https://example.com/fragment.jpg",
                provider="fake_preview",
                content_type="image/jpeg",
                image_bytes=b"jpeg-bytes",
                width_px=1800,
                height_px=1200,
            ),
        ),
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
    def __init__(self, language: str = "ru") -> None:
        self.language = language

    async def load_language(self) -> str:
        return self.language


class _FakeResultExporter:
    def __init__(self) -> None:
        self.rows = []
        self.stage1_rows = []
        self.stage2_rows = []
        self.chunk_review_rows = []
        self.fragment_review_rows = []
        self.parcel_review_rows = []
        self.selected_chunk_lot_plan_rows = []

    async def export_rows(self, rows):
        self.rows.extend(rows)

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
        self.fragment_review_rows.extend(rows)

    async def append_or_update_parcel_review_rows(self, rows):
        self.parcel_review_rows.extend(rows)

    async def append_or_update_selected_chunk_lot_plan_rows(self, rows):
        self.selected_chunk_lot_plan_rows.extend(rows)


def _normalized_payload(text: str) -> dict:
    return {
        "channel": "telegram",
        "source_identity": "5860759471",
        "external_user_id": "5860759471",
        "conversation_identity": "5860759471",
        "event_identity": "evt-1",
        "text": text,
        "content_type": "text",
    }


@pytest.fixture(autouse=True)
def _stub_spatial_planning_image(monkeypatch):
    monkeypatch.setattr(
        "src.services.geo_processing.spatial_planning._render_planning_image",
        lambda **_kwargs: b"planning-bytes",
    )


@pytest.fixture(autouse=True)
def _stub_selected_chunk_preview(monkeypatch):
    monkeypatch.setattr(
        "src.services.geo_processing.chunk_flow.fetch_and_store_selected_chunk_cadastre_preview",
        lambda **kwargs: __import__("asyncio").sleep(0, result=(kwargs.get("frame"), f"https://drive.google.com/{kwargs['job_id']}/selected_chunks/{kwargs['chunk'].region_name}_chunk {kwargs['chunk'].chunk_index}_cadastre.png")),
    )
    monkeypatch.setattr(
        "src.services.geo_processing.chunk_flow.fetch_and_store_selected_chunk_preview",
        lambda **kwargs: __import__("asyncio").sleep(0, result=(kwargs.get("frame"), f"https://drive.google.com/{kwargs['job_id']}/selected_chunks/{kwargs['chunk'].region_name}_chunk {kwargs['chunk'].chunk_index}.png")),
    )


def _build_orchestrator(
    *,
    messenger: _FakeMessenger | None = None,
    repository: _FakeTaskRepository | None = None,
    chunk_repository: _FakeRegionChunkMapRepository | None = None,
    intake_agent: _FakeGeoIntakeAgent | None = None,
    resolver: _FakeRegionResolver | None = None,
    parcel_provider: _FakeParcelProvider | None = None,
    imagery_provider: _FakeImageryProvider | None = None,
    image_annotator: _FakeImageAnnotator | None = None,
    chunk_map_renderer: _FakeChunkMapRenderer | None = None,
    object_storage: _FakeObjectStorage | None = None,
    vision_analyzer: _FakeVisionAnalyzer | None = None,
    scoring_settings_provider: _FakeScoringSettingsProvider | None = None,
    result_export_settings_provider: _FakeResultExportSettingsProvider | None = None,
    result_exporter: _FakeResultExporter | None = None,
    spatial_planning_agent: _FakeSpatialPlanningAgent | None = None,
) -> tuple[GeoIngressOrchestrator, _FakeMessenger, _FakeTaskRepository, _FakeRegionChunkMapRepository]:
    resolved_messenger = messenger or _FakeMessenger()
    resolved_repository = repository or _FakeTaskRepository()
    resolved_chunk_repository = chunk_repository or _FakeRegionChunkMapRepository()
    orchestrator = GeoIngressOrchestrator(
        settings=type("SettingsStub", (), {"result_export_language": "ru"})(),
        messaging_channel=resolved_messenger,
        task_repository=resolved_repository,
        geo_intake_agent=intake_agent or _FakeGeoIntakeAgent(),
        region_resolver=resolver or _FakeRegionResolver(),
        parcel_provider=parcel_provider or _FakeParcelProvider(),
        region_chunk_map_repository=resolved_chunk_repository,
        imagery_provider=imagery_provider or _FakeImageryProvider(),
        image_annotator=image_annotator or _FakeImageAnnotator(),
        chunk_map_renderer=chunk_map_renderer or _FakeChunkMapRenderer(),
        object_storage=object_storage or _FakeObjectStorage(),
        vision_analyzer=vision_analyzer or _FakeVisionAnalyzer(),
        spatial_planning_agent=spatial_planning_agent or _FakeSpatialPlanningAgent(),
        scoring_settings_provider=scoring_settings_provider or _FakeScoringSettingsProvider(),
        result_export_settings_provider=result_export_settings_provider or _FakeResultExportSettingsProvider(),
        result_exporter=result_exporter or _FakeResultExporter(),
        clock=_FakeClock(),
    )
    return orchestrator, resolved_messenger, resolved_repository, resolved_chunk_repository


@pytest.mark.asyncio
async def test_start_command_sends_onboarding_message():
    orchestrator, messenger, _repository, _chunk_repository = _build_orchestrator()

    result = await orchestrator.handle_normalized_message(_normalized_payload("/start"))

    assert result.status == "success"
    assert messenger.messages
    assert "GeoProperty Scout QLD" in messenger.messages[0][1]
    assert messenger.messages[0][2] is not None
    assert messenger.messages[0][2]["keyboard"][0][0]["text"] == "Район"
    assert messenger.messages[0][2]["keyboard"][0][1]["text"] == "Чанк"
    assert messenger.messages[0][2]["keyboard"][1][0]["text"] == "Лот/план"
    assert messenger.messages[0][2]["keyboard"][2][0]["text"] == "Возврат"


@pytest.mark.asyncio
async def test_main_menu_region_button_prompts_for_region_input():
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator()

    result = await orchestrator.handle_normalized_message(_normalized_payload("Район"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_region_input"
    assert messenger.messages[-1][2]["keyboard"][0][0]["text"] == "Район"


@pytest.mark.asyncio
async def test_main_menu_chunk_button_then_region_chunk_input_reuses_chunk_flow():
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator()

    first_result = await orchestrator.handle_normalized_message(_normalized_payload("Чанк"))

    assert first_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_chunk_input"

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("Carrara chunk 1"))

    assert second_result.status == "success"
    matching_jobs = [
        job
        for job in repository.jobs.values()
        if job.status == "awaiting_selection_mode" and job.selected_chunk_ids == [1]
    ]
    assert matching_jobs


@pytest.mark.asyncio
async def test_new_task_command_builds_chunk_map_for_unique_region():
    orchestrator, messenger, repository, chunk_repository = _build_orchestrator()

    result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_chunk_selection"
    assert latest_job.selected_region_name == "Carrara"
    assert latest_job.chunk_count == 1
    assert latest_job.chunk_map_link is not None
    assert chunk_repository.chunk_maps["LOC123"].chunk_count == 1
    assert len(messenger.messages) == 2
    assert "Район принят в обработку." in messenger.messages[0][1]
    assert "Карта чанков района готова." in messenger.messages[1][1]
    assert messenger.messages[1][2]["keyboard"][0][0]["text"] == "Выбрать чанк"
    assert messenger.messages[1][2]["keyboard"][1][0]["text"] == "Возврат"


@pytest.mark.asyncio
async def test_choose_chunk_button_prompts_for_chunk_number_after_chunk_map_ready():
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator()

    first_result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara"))

    assert first_result.status == "success"

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("Выбрать чанк"))

    assert second_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_chunk_selection"
    assert "Напишите номер чанка" in messenger.messages[-1][1]
    assert messenger.messages[-1][2]["keyboard"][0][0]["text"] == "Выбрать чанк"
    assert messenger.messages[-1][2]["keyboard"][1][0]["text"] == "Возврат"


@pytest.mark.asyncio
async def test_direct_chunk_request_prompts_for_review_mode_then_processes_whole_chunk():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara chunk 1"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert latest_job.selected_chunk_ids == [1]
    assert latest_job.selected_region_name == "Carrara"
    assert len(exporter.stage1_rows) == 0
    assert len(exporter.stage2_rows) == 0
    assert len(messenger.messages) == 3
    assert "Job ID:" in messenger.messages[0][1]
    assert latest_job.source_image_link is not None
    assert latest_job.stage1_planning_image_link is None
    assert messenger.messages[2][2] is not None
    assert messenger.messages[2][2]["keyboard"] is not None

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("whole chunk"))

    assert second_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "completed"
    assert latest_job.selected_chunk_ids == [1]
    assert latest_job.selected_region_name == "Carrara"
    assert latest_job.stage1_candidate_count == 2
    assert latest_job.stage2_review_count == 2
    assert latest_job.stage1_planning_image_link is None
    assert len(exporter.stage1_rows) == 2
    assert len(exporter.stage2_rows) == 2
    assert len(exporter.chunk_review_rows) == 1
    assert "Job ID:" in messenger.messages[1][1]


@pytest.mark.asyncio
async def test_whole_chunk_path_does_not_call_ai_puzzle_planner():
    class _ExplodingPuzzlePlanner(_FakeSpatialPlanningAgent):
        async def plan_chunk_puzzle_fragments(self, **_kwargs):
            raise AssertionError("whole_chunk must not call AI puzzle planning")

    exporter = _FakeResultExporter()
    orchestrator, _messenger, repository, _chunk_repository = _build_orchestrator(
        result_exporter=exporter,
        spatial_planning_agent=_ExplodingPuzzlePlanner(),
    )

    first_result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara chunk 1"))
    second_result = await orchestrator.handle_normalized_message(_normalized_payload("whole chunk"))

    assert first_result.status == "success"
    assert second_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "completed"
    assert len(exporter.chunk_review_rows) == 1


@pytest.mark.asyncio
async def test_duplicate_whole_chunk_delivery_while_queued_does_not_start_parallel_run(monkeypatch):
    async def _should_not_run(**_kwargs):
        raise AssertionError("duplicate queued whole_chunk event must not start another conveyor")

    monkeypatch.setattr(
        "src.services.geo_processing.chunk_mode_flow.run_selected_chunks",
        _should_not_run,
    )
    repository = _FakeTaskRepository()
    queued_job = ProcessingJob(
        job_id="geo-running-1",
        chat_id="5860759471",
        status="queued",
        raw_user_input="/new_task Carrara chunk 1",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        selected_chunk_ids=[1],
        selection_mode="whole_chunk",
        completed_batches=1,
        total_batches=3,
        batch_run_status="running",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )
    await repository.save_job(queued_job)
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(repository=repository)

    result = await orchestrator.handle_normalized_message(_normalized_payload("whole chunk"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.job_id == "geo-running-1"
    assert latest_job.status == "queued"
    assert messenger.messages


@pytest.mark.asyncio
async def test_new_task_region_parcel_fetch_failure_becomes_controlled_failed_result():
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(
        parcel_provider=_FailingParcelProvider(),
    )

    result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Molendinar"))

    assert result.status == "failed"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "failed"
    assert latest_job.errors
    assert latest_job.errors[-1].code == "parcel_fetch_failed"
    assert len(messenger.messages) == 2
    assert "РєР°РґР°СЃС‚СЂРѕРІС‹Рµ СѓС‡Р°СЃС‚РєРё" in messenger.messages[-1][1].lower() or "кадастровые участки" in messenger.messages[-1][1].lower()

@pytest.mark.asyncio
async def test_russian_chunk_phrase_prompts_for_mode_then_allows_multi_lot_plan_review():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    result = await orchestrator.handle_normalized_message(
        _normalized_payload("Coombabah 1 " + "чанк")
    )

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.selected_chunk_ids == [1]
    assert latest_job.status == "awaiting_selection_mode"
    assert len(messenger.messages) == 3

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("parcel"))

    assert second_result.status == "success"

    third_result = await orchestrator.handle_normalized_message(_normalized_payload("1RP100001, 2RP100001"))

    assert third_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert latest_job.selection_mode == "cadastral_parcel"
    assert latest_job.selected_parcel_ids == []
    assert len(exporter.parcel_review_rows) == 2
    assert exporter.stage2_rows == []


@pytest.mark.asyncio
async def test_chunk_mode_back_button_returns_user_to_review_menu():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    first_result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara chunk 1"))

    assert first_result.status == "success"
    second_result = await orchestrator.handle_normalized_message(_normalized_payload("parcel"))

    assert second_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert len(messenger.messages) == 4
    assert messenger.messages[3][2] is not None
    assert messenger.messages[3][2]["keyboard"] is not None


    third_result = await orchestrator.handle_normalized_message(_normalized_payload("Возврат"))

    assert third_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "cancelled"
    assert len(messenger.messages) == 5
    assert messenger.messages[4][2] is not None
    assert messenger.messages[4][2]["keyboard"] is not None


@pytest.mark.asyncio
async def test_chunk_mode_allows_parcel_review_with_cadastre_named_source_image():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara chunk 1"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("parcel parcel-001"))

    assert second_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert latest_job.selected_parcel_id is None
    assert latest_job.selection_mode == "cadastral_parcel"
    assert latest_job.source_image_link == "https://example.com/LOC123-chunk-001.jpg"
    assert len(exporter.parcel_review_rows) == 1
    assert exporter.stage2_rows == []
    assert len(messenger.messages) == 5
    assert messenger.messages[-1][2] is not None


@pytest.mark.asyncio
async def test_direct_cadastral_button_starts_query_prompt_without_chunk_processing():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    result = await orchestrator.handle_normalized_message(_normalized_payload("Проверить lot/plan"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_direct_parcel_query"
    assert len(exporter.parcel_review_rows) == 0
    assert len(messenger.messages) == 1
    assert "lot/plan" in messenger.messages[0][1].lower()
    assert messenger.messages[0][2] is not None
    assert messenger.messages[0][2]["keyboard"][0][0]["text"] == "Возврат"


@pytest.mark.asyncio
async def test_main_menu_cadastral_button_starts_direct_query_prompt():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    result = await orchestrator.handle_normalized_message(_normalized_payload("Лот/план"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_direct_parcel_query"
    assert messenger.messages[-1][2]["keyboard"][0][0]["text"] == "Возврат"


@pytest.mark.asyncio
async def test_direct_cadastral_query_runs_without_prior_region_processing():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    result = await orchestrator.handle_normalized_message(_normalized_payload("parcel parcel-001"))

    assert result.status in {"success", "degraded"}
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "completed"
    assert latest_job.selected_region_name == "Carrara"
    assert latest_job.selected_chunk_ids == []
    assert latest_job.selected_parcel_id == "parcel-001"
    assert len(exporter.parcel_review_rows) == 1
    assert exporter.parcel_review_rows[0].review_mode == "кадастровый участок"
    assert exporter.parcel_review_rows[0].chunk_id == "LOC123"
    assert exporter.parcel_review_rows[0].source_image_link is not None
    assert len(messenger.messages) == 2
    assert "точечная проверка lot/plan" in messenger.messages[-1][1].lower()
    assert "обнаружено:" in messenger.messages[-1][1].lower()
    assert "приоритет:" in messenger.messages[-1][1].lower()


@pytest.mark.asyncio
async def test_chunk_mode_accepts_plain_lot_plan_after_parcel_mode_selection():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    first_result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara chunk 1"))

    assert first_result.status == "success"

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("parcel"))

    assert second_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert latest_job.selection_mode == "cadastral_parcel"
    assert "lot/plan" in messenger.messages[-1][1].lower()

    third_result = await orchestrator.handle_normalized_message(_normalized_payload("1RP100001"))

    assert third_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert latest_job.selected_parcel_id is None
    assert latest_job.selection_mode == "cadastral_parcel"
    assert len(exporter.parcel_review_rows) == 1


@pytest.mark.asyncio
async def test_chunk_mode_accepts_plain_multi_lot_plan_after_parcel_mode_selection():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    first_result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara chunk 1"))

    assert first_result.status == "success"

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("parcel"))

    assert second_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert latest_job.selection_mode == "cadastral_parcel"

    third_result = await orchestrator.handle_normalized_message(_normalized_payload("1RP100001,2RP100001"))

    assert third_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert latest_job.selection_mode == "cadastral_parcel"
    assert latest_job.selected_parcel_ids == []
    assert len(exporter.parcel_review_rows) == 2


@pytest.mark.asyncio
async def test_chunk_mode_allows_consecutive_lot_plan_reviews_without_reselecting_chunk():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    first_result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara chunk 1"))
    assert first_result.status == "success"

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("parcel"))
    assert second_result.status == "success"

    third_result = await orchestrator.handle_normalized_message(_normalized_payload("1RP100001"))
    assert third_result.status == "success"

    fourth_result = await orchestrator.handle_normalized_message(_normalized_payload("2RP100001"))
    assert fourth_result.status == "success"

    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert latest_job.selection_mode == "cadastral_parcel"
    assert latest_job.selected_chunk_ids == [1]
    assert len(exporter.parcel_review_rows) == 2
    assert messenger.messages[-1][2] is not None


@pytest.mark.asyncio
async def test_direct_cadastral_query_with_multiple_matches_requests_confirmation():
    parcel_provider = _FakeParcelProvider(
        parcels=[
            CadastralParcel(
                parcel_id="parcel-001",
                lot_plan="1RP100001",
                address_text="12 Riverwalk Drive, Carrara",
                region_id="LOC123",
                geometry=ParcelGeometry(
                    geometry_type="polygon",
                    rings=[[
                        Coordinate(longitude=153.36, latitude=-28.01),
                        Coordinate(longitude=153.361, latitude=-28.01),
                        Coordinate(longitude=153.361, latitude=-28.011),
                    ]],
                    centroid=Coordinate(longitude=153.3605, latitude=-28.0105),
                    source_crs="EPSG:4326",
                ),
                source="fake_parcel_provider",
            ),
            CadastralParcel(
                parcel_id="parcel-002",
                lot_plan="2RP100001",
                address_text="12 Riverwalk Drive, Carrara",
                region_id="LOC123",
                geometry=ParcelGeometry(
                    geometry_type="polygon",
                    rings=[[
                        Coordinate(longitude=153.362, latitude=-28.012),
                        Coordinate(longitude=153.363, latitude=-28.012),
                        Coordinate(longitude=153.363, latitude=-28.013),
                    ]],
                    centroid=Coordinate(longitude=153.3625, latitude=-28.0125),
                    source_crs="EPSG:4326",
                ),
                source="fake_parcel_provider",
            ),
        ]
    )
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(
        result_exporter=exporter,
        parcel_provider=parcel_provider,
    )

    first_result = await orchestrator.handle_normalized_message(_normalized_payload("address 12 Riverwalk Drive"))

    assert first_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_direct_parcel_confirmation"
    assert latest_job.direct_parcel_candidate_ids == ["parcel-001", "parcel-002"]
    assert "несколько участков" in messenger.messages[-1][1].lower()

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("2"))

    assert second_result.status in {"success", "degraded"}
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "completed"
    assert latest_job.selected_parcel_id == "parcel-002"
    assert len(exporter.parcel_review_rows) == 1


@pytest.mark.asyncio
async def test_failed_whole_chunk_job_accepts_retry_batch_command(monkeypatch):
    async def _resume_selected_chunks(**kwargs):
        resumed_job = kwargs["job"].model_copy(
            update={
                "status": "completed",
                "failed_batch_index": None,
                "batch_run_status": "completed",
                "completed_batches": 2,
                "total_batches": 2,
                "fragment_count": 30,
                "stage1_puzzle_fragment_count": 30,
                "stage1_candidate_count": 30,
                "stage2_review_count": 30,
            }
        )
        return resumed_job, kwargs["chunk_map"]

    monkeypatch.setattr(
        "src.services.geo_processing.chunk_mode_flow.run_selected_chunks",
        _resume_selected_chunks,
    )
    repository = _FakeTaskRepository()
    failed_job = ProcessingJob(
        job_id="geo-failed-1",
        chat_id="5860759471",
        status="failed",
        raw_user_input="/new_task Carrara chunk 1",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        selected_chunk_ids=[1],
        selection_mode="whole_chunk",
        failed_batch_index=2,
        completed_batches=1,
        total_batches=2,
        batch_run_status="failed",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )
    await repository.save_job(failed_job)
    chunk_repository = _FakeRegionChunkMapRepository()
    await chunk_repository.save_chunk_map(
        RegionChunkMap(
            region_id="LOC123",
            region_name="Carrara",
            chunk_layout_version="chunk_layout_v2_backend",
            total_parcel_count=2,
            chunk_count=1,
            chunks=[
                RegionChunk(
                    chunk_id="LOC123-chunk-001",
                    chunk_index=1,
                    region_id="LOC123",
                    region_name="Carrara",
                    parcel_ids=["parcel-001", "parcel-002"],
                    parcel_count=2,
                    bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
                    bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
                    status="failed",
                )
            ],
        )
    )
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(
        repository=repository,
        chunk_repository=chunk_repository,
    )

    result = await orchestrator.handle_normalized_message(_normalized_payload("retry batch"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "completed"
    assert latest_job.failed_batch_index is None
    assert len(messenger.messages) == 2
    assert "батч 2" in messenger.messages[0][1]

@pytest.mark.asyncio
async def test_whole_chunk_flow_emits_batch_progress_message(monkeypatch):
    async def _progress_selected_chunks(**kwargs):
        progress_callback = kwargs["progress_callback"]
        pending_job = kwargs["job"].model_copy(
            update={
                "status": "queued",
                "stage1_total_parcel_count": 40,
                "stage1_processed_parcel_count": 0,
                "stage1_current_batch_parcel_count": 20,
                "stage1_last_batch_parcel_count": 20,
                "stage1_last_batch_candidate_count": 0,
                "stage1_candidate_count": 0,
                "stage2_review_count": 0,
                "completed_batches": 0,
                "total_batches": 2,
                "current_batch_index": 1,
                "batch_run_status": "stage1_running",
            }
        )
        await progress_callback(
            pending_job.model_copy(
                update={
                    "status": "partial",
                    "stage1_processed_parcel_count": 20,
                    "stage1_last_batch_candidate_count": 3,
                    "stage1_candidate_count": 3,
                    "stage2_review_count": 1,
                    "completed_batches": 1,
                    "current_batch_index": 2,
                    "batch_run_status": "stage1_running",
                }
            )
        )
        completed_job = pending_job.model_copy(
            update={
                "status": "completed",
                "stage1_processed_parcel_count": 40,
                "stage1_last_batch_candidate_count": 2,
                "stage1_candidate_count": 5,
                "stage2_review_count": 2,
                "completed_batches": 2,
                "current_batch_index": 2,
                "batch_run_status": "completed",
            }
        )
        return completed_job, kwargs["chunk_map"]

    monkeypatch.setattr(
        "src.services.geo_processing.chunk_mode_flow.run_selected_chunks",
        _progress_selected_chunks,
    )
    repository = _FakeTaskRepository()
    chunk_repository = _FakeRegionChunkMapRepository()
    await chunk_repository.save_chunk_map(
        RegionChunkMap(
            region_id="LOC123",
            region_name="Carrara",
            chunk_layout_version="chunk_layout_v2_backend",
            total_parcel_count=2,
            chunk_count=1,
            chunks=[
                RegionChunk(
                    chunk_id="LOC123-chunk-001",
                    chunk_index=1,
                    region_id="LOC123",
                    region_name="Carrara",
                    parcel_ids=["parcel-001", "parcel-002"],
                    parcel_count=2,
                    bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
                    bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
                    status="not_started",
                )
            ],
        )
    )
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(
        repository=repository,
        chunk_repository=chunk_repository,
    )

    await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara chunk 1"))
    result = await orchestrator.handle_normalized_message(_normalized_payload("whole chunk"))

    assert result.status == "success"
    assert any("Прогресс обработки чанка." in text for _chat_id, text, _keyboard in messenger.messages)
    assert any("Лот/планов в батче: 20" in text for _chat_id, text, _keyboard in messenger.messages)
    assert any("Кандидатов в батче: 3" in text for _chat_id, text, _keyboard in messenger.messages)


@pytest.mark.asyncio
async def test_failed_whole_chunk_completion_exposes_recovery_keyboard(monkeypatch):
    async def _failed_selected_chunks(**kwargs):
        failed_job = kwargs["job"].model_copy(
            update={
                "status": "failed",
                "failed_batch_index": 2,
                "batch_run_status": "failed",
                "completed_batches": 1,
                "total_batches": 2,
                "fragment_count": 24,
                "stage1_puzzle_fragment_count": 24,
                "stage1_candidate_count": 12,
                "stage2_review_count": 8,
            }
        )
        return failed_job, kwargs["chunk_map"]

    monkeypatch.setattr(
        "src.services.geo_processing.chunk_mode_flow.run_selected_chunks",
        _failed_selected_chunks,
    )
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(result_exporter=exporter)

    first_result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara chunk 1"))
    assert first_result.status == "success"

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("whole chunk"))

    assert second_result.status == "failed"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "failed"
    assert messenger.messages[-1][2] is not None
    assert messenger.messages[-1][2]["keyboard"][0][0]["text"] in {"Retry Batch", "Повторить батч"}
    assert messenger.messages[-1][2]["keyboard"][1][0]["text"] in {"Restart Chunk", "Перезапустить chunk"}


@pytest.mark.asyncio
async def test_whole_chunk_job_accepts_restart_chunk_command(monkeypatch):
    async def _restart_selected_chunks(**kwargs):
        restarted_job = kwargs["job"].model_copy(
            update={
                "status": "completed",
                "failed_batch_index": None,
                "batch_run_status": "completed",
                "completed_batches": 2,
                "total_batches": 2,
                "fragment_count": 30,
                "stage1_puzzle_fragment_count": 30,
                "stage1_candidate_count": 30,
                "stage2_review_count": 30,
            }
        )
        return restarted_job, kwargs["chunk_map"]

    monkeypatch.setattr(
        "src.services.geo_processing.chunk_mode_flow.run_selected_chunks",
        _restart_selected_chunks,
    )
    repository = _FakeTaskRepository()
    failed_job = ProcessingJob(
        job_id="geo-failed-2",
        chat_id="5860759471",
        status="failed",
        raw_user_input="/new_task Carrara chunk 1",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        selected_chunk_ids=[1],
        selection_mode="whole_chunk",
        failed_batch_index=2,
        completed_batches=1,
        total_batches=2,
        batch_run_status="failed",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )
    await repository.save_job(failed_job)
    chunk_repository = _FakeRegionChunkMapRepository()
    await chunk_repository.save_chunk_map(
        RegionChunkMap(
            region_id="LOC123",
            region_name="Carrara",
            chunk_layout_version="chunk_layout_v2_backend",
            total_parcel_count=2,
            chunk_count=1,
            chunks=[
                RegionChunk(
                    chunk_id="LOC123-chunk-001",
                    chunk_index=1,
                    region_id="LOC123",
                    region_name="Carrara",
                    parcel_ids=["parcel-001", "parcel-002"],
                    parcel_count=2,
                    bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
                    bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
                    status="failed",
                )
            ],
        )
    )
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(
        repository=repository,
        chunk_repository=chunk_repository,
    )

    result = await orchestrator.handle_normalized_message(_normalized_payload("restart chunk"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "completed"
    assert latest_job.failed_batch_index is None
    assert len(messenger.messages) == 2
    assert "батча 1" in messenger.messages[0][1]


@pytest.mark.asyncio
async def test_ambiguous_region_still_requests_confirmation_then_prompts_for_mode():
    resolver = _FakeRegionResolver(
        regions=[
            _build_region("LOC123", "Carrara", 153.36),
            _build_region("LOC999", "Carrara Waters", 153.46),
        ]
    )
    repository = _FakeTaskRepository()
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, chunk_repository = _build_orchestrator(
        repository=repository,
        resolver=resolver,
        result_exporter=exporter,
    )

    first_result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara"))

    assert first_result.status == "success"
    pending_job = await repository.find_latest_job_for_chat("5860759471")
    assert pending_job is not None
    assert pending_job.status == "awaiting_confirmation"
    assert pending_job.confirmation_region_ids == ["LOC123", "LOC999"]

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("1"))

    assert second_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_chunk_selection"
    assert latest_job.chunk_map_link is not None
    assert chunk_repository.chunk_maps["LOC123"].map_image_link is not None
    assert "Job ID:" in messenger.messages[1][1]
    assert chunk_repository.chunk_maps["LOC123"].map_image_link in messenger.messages[2][1]

    third_result = await orchestrator.handle_normalized_message(_normalized_payload("1"))

    assert third_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert len(messenger.messages) == 5
    assert len(exporter.selected_chunk_lot_plan_rows) == 2
    assert "Job ID:" in messenger.messages[4][1]
    assert "Чанк выбран." in messenger.messages[4][1]
    assert "Проверить lot/plan" in messenger.messages[4][1]

    fourth_result = await orchestrator.handle_normalized_message(_normalized_payload("whole chunk"))

    assert fourth_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "completed"
    assert latest_job.stage1_candidate_count == 2
    assert latest_job.stage2_review_count == 2
    assert len(exporter.chunk_review_rows) == 1
    assert len(messenger.messages) >= 6

@pytest.mark.asyncio
async def test_confirmation_with_selected_chunk_prompts_for_mode_then_processes():
    repository = _FakeTaskRepository()
    pending_job = ProcessingJob(
        job_id="geo-1",
        chat_id="5860759471",
        status="awaiting_confirmation",
        raw_user_input="/new_task Carrara chunk 1",
        requested_regions=["Carrara"],
        selected_chunk_ids=[1],
        confirmation_options=["Carrara"],
        confirmation_region_ids=["LOC123"],
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )
    await repository.save_job(pending_job)
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(
        repository=repository,
        result_exporter=exporter,
    )

    result = await orchestrator.handle_normalized_message(_normalized_payload("YES"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert latest_job.selected_chunk_ids == [1]
    assert len(exporter.stage2_rows) == 0
    assert exporter.fragment_review_rows == []
    assert exporter.parcel_review_rows == []
    assert len(exporter.selected_chunk_lot_plan_rows) == 2
    assert len(messenger.messages) == 3
    assert "Job ID:" in messenger.messages[0][1]
    assert "Чанк выбран." in messenger.messages[2][1]
    assert "Проверить lot/plan" in messenger.messages[2][1]

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("whole chunk"))

    assert second_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "completed"
    assert latest_job.stage2_review_count == 2
    assert len(exporter.stage2_rows) == 2
    assert len(exporter.chunk_review_rows) == 1
    assert len(messenger.messages) >= 4

@pytest.mark.asyncio
async def test_direct_chunk_request_with_no_findings_keeps_zero_exports():
    exporter = _FakeResultExporter()
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator(
        result_exporter=exporter,
        vision_analyzer=_FakeEmptyVisionAnalyzer(),
    )

    result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara chunk 1"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_selection_mode"
    assert len(messenger.messages) == 3

    second_result = await orchestrator.handle_normalized_message(_normalized_payload("whole chunk"))

    assert second_result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.stage1_candidate_count == 0
    assert latest_job.stage2_review_count == 0
    assert latest_job.results_sheet_exported is True
    assert exporter.stage1_rows == []
    assert exporter.stage2_rows == []
    assert len(exporter.chunk_review_rows) == 1
    assert len(messenger.messages) >= 4

@pytest.mark.asyncio
async def test_status_command_reports_chunk_selection_state():
    orchestrator, messenger, repository, _chunk_repository = _build_orchestrator()
    await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara"))
    messenger.messages.clear()

    result = await orchestrator.handle_normalized_message(_normalized_payload("/status"))

    assert result.status == "success"
    latest_job = await repository.find_latest_job_for_chat("5860759471")
    assert latest_job is not None
    assert latest_job.status == "awaiting_chunk_selection"
    assert "Job ID" in messenger.messages[0][1]


@pytest.mark.asyncio
async def test_status_for_region_uses_persisted_chunk_map_state():
    orchestrator, messenger, _repository, chunk_repository = _build_orchestrator()
    await orchestrator.handle_normalized_message(_normalized_payload("Carrara"))
    chunk_map = chunk_repository.chunk_maps["LOC123"]
    chunk_repository.chunk_maps["LOC123"] = chunk_map.model_copy(
        update={
            "chunks": [
                chunk.model_copy(update={"status": "completed"})
                for chunk in chunk_map.chunks
            ]
        }
    )
    messenger.messages.clear()

    result = await orchestrator.handle_normalized_message(_normalized_payload("show status for Carrara"))

    assert result.status == "success"
    assert "Статус чанков для Carrara:" in messenger.messages[0][1]
    assert "Завершены: 1" in messenger.messages[0][1]


@pytest.mark.asyncio
async def test_result_command_reports_two_stage_export_when_available():
    repository = _FakeTaskRepository()
    completed_job = ProcessingJob(
        job_id="geo-1",
        chat_id="5860759471",
        status="completed",
        raw_user_input="/new_task Carrara chunk 1",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        selected_chunk_ids=[1],
        chunk_count=1,
        chunk_map_link="https://drive.google.com/file/d/chunk-map/view",
        parcel_count=2,
        fragment_count=1,
        source_image_link="https://drive.google.com/file/d/source/view",
        source_image_fragment_id="LOC123-fragment-001",
        stage1_candidate_count=2,
        stage2_review_count=2,
        preview_result_row_count=2,
        stage1_sheet_exported=True,
        stage2_sheet_exported=True,
        results_sheet_exported=True,
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
    )
    await repository.save_job(completed_job)
    orchestrator, messenger, _repository, _chunk_repository = _build_orchestrator(repository=repository)

    result = await orchestrator.handle_normalized_message(_normalized_payload("/result"))

    assert result.status == "success"
    assert "Job ID: geo-1" in messenger.messages[0][1]


@pytest.mark.asyncio
async def test_geo_intake_failure_returns_degraded_reply_instead_of_raising():
    orchestrator, messenger, _repository, _chunk_repository = _build_orchestrator(
        intake_agent=_FailingGeoIntakeAgent(),
    )

    result = await orchestrator.handle_normalized_message(_normalized_payload("Carrara"))

    assert result.status == "degraded"
    assert result.error_type == "geo_intake_runtime_failed"
    assert messenger.messages
    assert "обработать запрос через AI" in messenger.messages[-1][1]
    assert messenger.messages[-1][2] is not None

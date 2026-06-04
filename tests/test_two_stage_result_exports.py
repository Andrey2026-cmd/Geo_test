from types import SimpleNamespace

import pytest

from src.adapters.spreadsheets.google_sheets.result_exporter import GoogleSheetsResultExporter
from src.domain.jobs import Stage1CandidateRow, Stage2ReviewRow
from src.use_cases.result_export import (
    build_chunk_review_rows,
    build_fragment_review_row,
    build_parcel_review_row,
    build_stage1_candidate_rows,
    build_stage2_review_rows,
)
from src.domain.geo import CadastralParcel, Coordinate, ParcelGeometry
from src.domain.scoring import ScoringResult, Stage2ReviewResult
from src.domain.geo import MapFragment
from src.domain.imagery import ImageZone, VisionFeature, VisionFinding


class _FakeCredentials:
    def __init__(self) -> None:
        self.token = "sheet-token"

    def refresh(self, request) -> None:
        self.token = "sheet-token"


class _FakeResponse:
    def __init__(self, payload: dict | None = None) -> None:
        self._payload = payload or {}

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _FakeAsyncClient:
    calls: list[tuple[str, str, dict]] = []
    sheet_names: list[str] = []
    values_by_range: dict[str, list[list[str]]] = {}

    def __init__(self, *args, **kwargs) -> None:
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def get(self, url: str, headers: dict, params: dict) -> _FakeResponse:
        self.calls.append(("GET", url, {"headers": headers, "params": params}))
        if "/values/" in url:
            range_name = url.split("/values/", 1)[1]
            return _FakeResponse({"values": self.values_by_range.get(range_name, [])})
        return _FakeResponse(
            {
                "sheets": [
                    {"properties": {"title": sheet_name}}
                    for sheet_name in self.sheet_names
                ]
            }
        )

    async def put(self, url: str, headers: dict, params: dict, json: dict) -> _FakeResponse:
        self.calls.append(("PUT", url, {"headers": headers, "params": params, "json": json}))
        return _FakeResponse()

    async def post(self, url: str, headers: dict, json: dict, params: dict | None = None) -> _FakeResponse:
        self.calls.append(("POST", url, {"headers": headers, "params": params or {}, "json": json}))
        if "Stage1Candidates!A:V:append" in url:
            return _FakeResponse({"updates": {"updatedRange": "Stage1Candidates!A2:V2"}})
        return _FakeResponse()


def _parcel(parcel_id: str) -> CadastralParcel:
    return CadastralParcel(
        parcel_id=parcel_id,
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
        source="test",
    )


def test_build_stage1_candidate_rows_filters_to_candidates_only():
    rows = build_stage1_candidate_rows(
        job_id="job-1",
        region_name="Carrara",
        parcels=[_parcel("parcel-1")],
        candidate_results=[
            ScoringResult(
                parcel_id="parcel-1",
                score=30,
                status="medium_priority",
                confidence=0.82,
                applied_feature_keys=["green_pool"],
                explanation="green_pool",
                review_stage="stage1_screening",
                screening_decision="candidate",
                screening_reason="Stage 1 candidate triggered by: green_pool",
            )
        ],
        screening_image_links_by_parcel={"parcel-1": "https://drive.google.com/screening"},
        export_language="en",
    )

    assert len(rows) == 1
    assert rows[0].parcel_id == "parcel-1"
    assert rows[0].stage1_candidate_signals == "green_pool"


def test_build_stage2_review_rows_uses_final_ai_certainty_contract():
    rows = build_stage2_review_rows(
        job_id="job-1",
        region_name="Carrara",
        parcels=[_parcel("parcel-1")],
        review_results=[
            Stage2ReviewResult(
                parcel_id="parcel-1",
                stage1_candidate_signals=["green_pool"],
                stage2_final_signals=["green_pool", "junk"],
                ai_certainty_decision="probable_sign",
                decision_reason="Stage 2 found likely signals for this parcel: green_pool, junk.",
                uncertainty_comment="AI sees likely evidence, but certainty is not high enough to mark the signal as fully clear.",
                confidence=0.78,
            )
        ],
        screening_image_links_by_parcel={"parcel-1": "https://drive.google.com/screening"},
        detailed_review_image_links_by_parcel={"parcel-1": "https://drive.google.com/detail"},
        annotated_image_links_by_parcel={"parcel-1": "https://drive.google.com/annotated"},
        export_language="en",
    )

    assert len(rows) == 1
    assert rows[0].ai_certainty == "probable sign"
    assert rows[0].detailed_review_image_link == "https://drive.google.com/detail"
    assert rows[0].idempotency_key == "job-1|parcel-1|stage2"


@pytest.mark.asyncio
async def test_google_sheets_result_exporter_writes_stage1_and_stage2_tabs(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.result_exporter.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr("src.adapters.spreadsheets.google_sheets.result_exporter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.sheet_names = ["Results"]
    _FakeAsyncClient.values_by_range = {}
    exporter = GoogleSheetsResultExporter(settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id"))

    await exporter.export_stage1_candidates(
        [
            Stage1CandidateRow(
                job_id="job-1",
                region_name="Carrara",
                parcel_id="parcel-1",
                address_text="12 Riverwalk Drive, Carrara",
                stage1_candidate_signals="green_pool",
                stage1_candidate_reason="Stage 1 candidate triggered by: green_pool",
                screening_confidence=0.82,
                screening_image_link="https://drive.google.com/screening",
                idempotency_key="job-1|chunk-1|fragment-1|parcel-1|stage1",
            )
        ]
    )
    await exporter.export_stage2_reviews(
        [
            Stage2ReviewRow(
                job_id="job-1",
                region_name="Carrara",
                parcel_id="parcel-1",
                address_text="12 Riverwalk Drive, Carrara",
                stage1_candidate_signals="green_pool",
                stage2_final_signals="green_pool",
                ai_certainty="clear sign",
                decision_reason="Stage 2 clearly confirmed these signals: green_pool.",
                uncertainty_comment="No major ambiguity detected by AI during detailed review.",
                screening_image_link="https://drive.google.com/screening",
                detailed_review_image_link="https://drive.google.com/detail",
                annotated_image_link="https://drive.google.com/annotated",
                idempotency_key="job-1|parcel-1|stage2",
            )
        ]
    )

    assert len(_FakeAsyncClient.calls) == 12
    assert _FakeAsyncClient.calls[0][0] == "GET"
    assert _FakeAsyncClient.calls[1][0] == "POST"
    assert ":batchUpdate" in _FakeAsyncClient.calls[1][1]
    assert "Stage1Candidates" in str(_FakeAsyncClient.calls[1][2]["json"])
    assert "Stage1Candidates!A1:V1" in _FakeAsyncClient.calls[2][1]
    assert _FakeAsyncClient.calls[3][0] == "PUT"
    assert _FakeAsyncClient.calls[4][0] == "GET"
    assert "Stage1Candidates!A:V" in _FakeAsyncClient.calls[4][1]
    assert "Stage1Candidates!A:V:append" in _FakeAsyncClient.calls[5][1]
    assert _FakeAsyncClient.calls[6][0] == "GET"
    assert _FakeAsyncClient.calls[7][0] == "POST"
    assert ":batchUpdate" in _FakeAsyncClient.calls[7][1]
    assert "Stage2Review" in str(_FakeAsyncClient.calls[7][2]["json"])
    assert "Stage2Review!A1:M1" in _FakeAsyncClient.calls[8][1]
    assert _FakeAsyncClient.calls[9][0] == "PUT"
    assert "Stage2Review!A:M" in _FakeAsyncClient.calls[10][1]
    assert _FakeAsyncClient.calls[11][0] == "POST"
    assert "Stage2Review!A:M:append" in _FakeAsyncClient.calls[11][1]


@pytest.mark.asyncio
async def test_google_sheets_result_exporter_appends_and_updates_stage1_rows(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.result_exporter.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr("src.adapters.spreadsheets.google_sheets.result_exporter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.sheet_names = ["Stage1Candidates"]
    _FakeAsyncClient.values_by_range = {}
    exporter = GoogleSheetsResultExporter(settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id"))

    row = Stage1CandidateRow(
        job_id="job-1",
        region_name="Carrara",
        chunk_id="chunk-1",
        fragment_id="fragment-1",
        parcel_id="parcel-1",
        address_text="12 Riverwalk Drive, Carrara",
        coordinates="-28.01,153.36",
        ai_score=55,
        ai_confidence=0.82,
        found_features="green_pool",
        reason="Detected green pool",
        stage1_candidate_signals="green_pool",
        stage1_candidate_reason="Stage 1 candidate triggered by: green_pool",
        screening_confidence=0.82,
        screening_image_status="uploading",
        stage2_status="pending",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:00:00+00:00",
        idempotency_key="job-1|chunk-1|fragment-1|parcel-1|stage1",
    )

    row_numbers = await exporter.append_stage1_candidates([row])
    assert row_numbers == [2]

    updated_row = row.model_copy(
        update={
            "sheet_row_number": 2,
            "screening_image_status": "uploaded",
            "screening_image_link": "https://drive.google.com/screening",
            "stage2_status": "selected",
            "updated_at": "2026-05-18T10:05:00+00:00",
        }
    )
    await exporter.update_stage1_candidates([updated_row])


@pytest.mark.asyncio
async def test_google_sheets_result_exporter_reuses_existing_stage1_candidate_row(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.result_exporter.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr("src.adapters.spreadsheets.google_sheets.result_exporter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.sheet_names = ["Stage1Candidates"]
    _FakeAsyncClient.values_by_range = {
        "Stage1Candidates!A1:V1": [[
            "job_id",
            "region_name",
            "chunk_id",
            "fragment_id",
            "parcel_id",
            "address_text",
            "coordinates",
            "ai_score",
            "ai_confidence",
            "found_features",
            "reason",
            "stage1_candidate_signals",
            "stage1_candidate_reason",
            "screening_confidence",
            "status",
            "screening_image_status",
            "screening_image_link",
            "screening_image_error",
            "stage2_status",
            "created_at",
            "updated_at",
            "idempotency_key",
        ]],
        "Stage1Candidates!A:V": [[
            "job_id",
            "region_name",
            "chunk_id",
            "fragment_id",
            "parcel_id",
            "address_text",
            "coordinates",
            "ai_score",
            "ai_confidence",
            "found_features",
            "reason",
            "stage1_candidate_signals",
            "stage1_candidate_reason",
            "screening_confidence",
            "status",
            "screening_image_status",
            "screening_image_link",
            "screening_image_error",
            "stage2_status",
            "created_at",
            "updated_at",
            "idempotency_key",
        ], [
            "job-1",
            "Carrara",
            "chunk-1",
            "fragment-1",
            "parcel-1",
            "12 Riverwalk Drive, Carrara",
            "-28.01,153.36",
            "55",
            "0.82",
            "green_pool",
            "Detected green pool",
            "green_pool",
            "Stage 1 candidate triggered by: green_pool",
            "0.82",
            "stage1_candidate",
            "uploaded",
            "https://drive.google.com/screening",
            "",
            "selected",
            "2026-05-18T10:00:00+00:00",
            "2026-05-18T10:05:00+00:00",
            "job-1|chunk-1|fragment-1|parcel-1|stage1",
        ]],
    }
    exporter = GoogleSheetsResultExporter(settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id"))

    row = Stage1CandidateRow(
        job_id="job-1",
        region_name="Carrara",
        chunk_id="chunk-1",
        fragment_id="fragment-1",
        parcel_id="parcel-1",
        address_text="12 Riverwalk Drive, Carrara",
        coordinates="-28.01,153.36",
        ai_score=55,
        ai_confidence=0.82,
        found_features="green_pool",
        reason="Detected green pool",
        stage1_candidate_signals="green_pool",
        stage1_candidate_reason="Stage 1 candidate triggered by: green_pool",
        screening_confidence=0.82,
        screening_image_status="uploaded",
        screening_image_link="https://drive.google.com/screening",
        stage2_status="selected",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:06:00+00:00",
        idempotency_key="job-1|chunk-1|fragment-1|parcel-1|stage1",
    )

    row_numbers = await exporter.append_stage1_candidates([row])

    assert row_numbers == [2]
    assert any("values:batchUpdate" in call[1] for call in _FakeAsyncClient.calls)
    assert not any("Stage1Candidates!A:V:append" in call[1] for call in _FakeAsyncClient.calls if call[0] == "POST")
    assert any("Stage1Candidates!A1:V1" in call[1] for call in _FakeAsyncClient.calls)
    assert any("Stage1Candidates!A2:V2" in str(call[2].get("json", {})) for call in _FakeAsyncClient.calls)


def test_build_review_mode_rows():
    parcel = _parcel("parcel-1")
    fragment = MapFragment(
        fragment_id="fragment-1",
        region_id="LOC123",
        parcel_ids=["parcel-1"],
        analysis_parcel_ids=["parcel-1"],
        deferred_parcel_ids=[],
        bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
        bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
        target_width_px=1800,
        target_height_px=1200,
    )
    findings = [
        VisionFinding(
            parcel_id="parcel-1",
            feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
            confidence=0.9,
            evidence_description="Pool appears green.",
            image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
        )
    ]
    scoring_result = ScoringResult(
        parcel_id="parcel-1",
        score=30,
        status="medium_priority",
        confidence=0.9,
        applied_feature_keys=["green_pool"],
        explanation="green_pool",
        review_stage="stage1_screening",
        screening_decision="candidate",
        screening_reason="Stage 1 candidate triggered by: green_pool",
    )
    review_result = Stage2ReviewResult(
        parcel_id="parcel-1",
        stage1_candidate_signals=["green_pool"],
        stage2_final_signals=["green_pool"],
        ai_certainty_decision="probable_sign",
        decision_reason="Stage 2 found likely signals for this parcel: green_pool.",
        uncertainty_comment="AI sees likely evidence.",
        confidence=0.9,
    )

    chunk_rows = build_chunk_review_rows(
        processed_at="2026-05-18T10:00:00+00:00",
        job_id="job-1",
        region_name="Carrara",
        chunk_id="chunk-1",
        chunk_index=1,
        fragments=[fragment],
        parcels=[parcel],
        findings_by_fragment_id={"fragment-1": findings},
        scores_by_fragment_id={"fragment-1": [scoring_result]},
        source_image_links_by_fragment_id={"fragment-1": "https://drive/source"},
        annotated_image_links_by_fragment_id={"fragment-1": "https://drive/annotated"},
    )
    fragment_row = build_fragment_review_row(
        processed_at="2026-05-18T10:00:00+00:00",
        job_id="job-1",
        region_name="Carrara",
        chunk_id="1",
        chunk_index=1,
        fragment_index=1,
        fragment=fragment,
        parcels=[parcel],
        findings=findings,
        scoring_results=[scoring_result],
        review_results=[review_result],
        source_image_link="https://drive/chunk",
        detailed_review_image_link="https://drive/detail",
        annotated_image_link="https://drive/annotated",
        export_language="en",
    )
    parcel_row = build_parcel_review_row(
        processed_at="2026-05-18T10:00:00+00:00",
        job_id="job-1",
        region_name="Carrara",
        chunk_id="1",
        fragment_id="fragment-1",
        parcel=parcel,
        scoring_result=scoring_result,
        review_result=review_result,
        parcel_findings=findings,
        source_image_link="https://drive/chunk",
        detailed_review_image_link="https://drive/detail",
        annotated_image_link="https://drive/annotated",
        export_language="en",
    )

    assert chunk_rows[0].cadastral_addresses == "12 Riverwalk Drive, Carrara"
    assert chunk_rows[0].idempotency_key == "job-1|whole_chunk|chunk-1|fragment-1"
    assert fragment_row.affected_addresses == "12 Riverwalk Drive, Carrara"
    assert fragment_row.ai_certainty == "probable sign"
    assert parcel_row.address_text == "12 Riverwalk Drive, Carrara"
    assert parcel_row.coordinates == "-28.010500,153.360500"
    assert parcel_row.final_status == "medium_priority"

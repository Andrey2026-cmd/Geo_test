from types import SimpleNamespace

import pytest

from src.adapters.spreadsheets.google_sheets.result_exporter import GoogleSheetsResultExporter
from src.domain.jobs import ChunkReviewRow, FragmentReviewRow, ParcelReviewRow, ResultRow, SelectedChunkLotPlanRow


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

    async def post(
        self,
        url: str,
        headers: dict,
        params: dict | None = None,
        json: dict | None = None,
    ) -> _FakeResponse:
        self.calls.append(("POST", url, {"headers": headers, "params": params or {}, "json": json or {}}))
        return _FakeResponse()


@pytest.mark.asyncio
async def test_export_rows_writes_headers_and_appends_values(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.result_exporter.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr("src.adapters.spreadsheets.google_sheets.result_exporter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.values_by_range = {}
    exporter = GoogleSheetsResultExporter(
        settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id")
    )
    rows = [
        ResultRow(
            job_id="job-1",
            region_name="Merrimac",
            parcel_id="parcel-1",
            address_text="12 Riverwalk Drive, Merrimac",
            coordinates="-28.02,153.36",
            found_features="green_pool,junk",
            confidence=0.82,
            score=50,
            status="high_priority",
            review_stage="stage1_screening",
            candidate_decision="candidate",
            candidate_reason="Stage 1 candidate triggered by: green_pool, junk",
            reason="green_pool, junk",
            source_image_link="https://drive.google.com/source",
            annotated_image_link="https://drive.google.com/annotated",
        )
    ]

    await exporter.export_rows(rows)

    assert len(_FakeAsyncClient.calls) == 5
    assert _FakeAsyncClient.calls[0][0] == "GET"
    assert _FakeAsyncClient.calls[1][0] == "POST"
    assert ":batchUpdate" in _FakeAsyncClient.calls[1][1]
    assert "Results" in str(_FakeAsyncClient.calls[1][2].get("json", {}))
    assert _FakeAsyncClient.calls[2][0] == "GET"
    assert "Results!A1:O1" in _FakeAsyncClient.calls[2][1]
    assert _FakeAsyncClient.calls[3][0] == "PUT"
    assert _FakeAsyncClient.calls[4][0] == "POST"
    assert _FakeAsyncClient.calls[4][2]["json"]["values"][0][0] == "job-1"
    assert _FakeAsyncClient.calls[4][2]["json"]["values"][0][3] == "12 Riverwalk Drive, Merrimac"


@pytest.mark.asyncio
async def test_review_mode_exports_route_rows_to_dedicated_tabs(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.result_exporter.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr("src.adapters.spreadsheets.google_sheets.result_exporter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.values_by_range = {
        "ChunkReview!A:X": [["processed_at", "job_id", "region_name", "review_mode", "chunk_id", "fragment_id", "fragment_label", "parcel_count", "cadastral_addresses", "parcel_ids", "ai_summary", "found_features", "candidate_parcel_count", "candidate_addresses", "high_priority_count", "medium_priority_count", "max_ai_score", "avg_ai_confidence", "map_link", "source_image_link", "annotated_image_link", "status", "error_message", "idempotency_key"]],
        "FragmentReview!A:AA": [["processed_at", "job_id", "region_name", "review_mode", "chunk_id", "fragment_id", "fragment_label", "parcel_count", "cadastral_addresses", "parcel_ids", "target_area_description", "ai_summary", "found_features", "affected_parcel_ids", "affected_addresses", "ai_score", "ai_confidence", "ai_certainty", "decision_reason", "uncertainty_comment", "map_link", "source_image_link", "detailed_review_image_link", "annotated_image_link", "status", "error_message", "idempotency_key"]],
        "ParcelReview!A:W": [["processed_at", "job_id", "region_name", "review_mode", "chunk_id", "fragment_id", "parcel_id", "address_text", "coordinates", "ai_score", "ai_confidence", "ai_certainty", "final_status", "found_features", "decision_reason", "uncertainty_comment", "map_link", "source_image_link", "detailed_review_image_link", "annotated_image_link", "status", "error_message", "idempotency_key"]],
        "ChunkReview!A1:X1": [["processed_at", "job_id", "region_name", "review_mode", "chunk_id", "fragment_id", "fragment_label", "parcel_count", "cadastral_addresses", "parcel_ids", "ai_summary", "found_features", "candidate_parcel_count", "candidate_addresses", "high_priority_count", "medium_priority_count", "max_ai_score", "avg_ai_confidence", "map_link", "source_image_link", "annotated_image_link", "status", "error_message", "idempotency_key"]],
        "FragmentReview!A1:AA1": [["processed_at", "job_id", "region_name", "review_mode", "chunk_id", "fragment_id", "fragment_label", "parcel_count", "cadastral_addresses", "parcel_ids", "target_area_description", "ai_summary", "found_features", "affected_parcel_ids", "affected_addresses", "ai_score", "ai_confidence", "ai_certainty", "decision_reason", "uncertainty_comment", "map_link", "source_image_link", "detailed_review_image_link", "annotated_image_link", "status", "error_message", "idempotency_key"]],
        "ParcelReview!A1:W1": [["processed_at", "job_id", "region_name", "review_mode", "chunk_id", "fragment_id", "parcel_id", "address_text", "coordinates", "ai_score", "ai_confidence", "ai_certainty", "final_status", "found_features", "decision_reason", "uncertainty_comment", "map_link", "source_image_link", "detailed_review_image_link", "annotated_image_link", "status", "error_message", "idempotency_key"]],
    }
    _FakeAsyncClient.sheet_names = ["ChunkReview", "FragmentReview", "ParcelReview"]
    exporter = GoogleSheetsResultExporter(settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id"))

    await exporter.append_or_update_chunk_review_rows(
        [
            ChunkReviewRow(
                processed_at="2026-05-20T10:00:00+00:00",
                job_id="job-1",
                region_name="Carrara",
                review_mode="whole_chunk",
                chunk_id="chunk-1",
                fragment_id="fragment-1",
                fragment_label="Chunk 1 / Fragment 1",
                parcel_count=2,
                cadastral_addresses="12 Riverwalk Drive\n14 Riverwalk Drive",
                parcel_ids="parcel-1\nparcel-2",
                ai_summary="AI found green_pool across this fragment.",
                found_features="green_pool",
                candidate_parcel_count=1,
                candidate_addresses="12 Riverwalk Drive",
                high_priority_count=0,
                medium_priority_count=1,
                max_ai_score=30,
                avg_ai_confidence=0.82,
                source_image_link="https://drive/source",
                annotated_image_link="https://drive/annotated",
                status="completed",
                idempotency_key="job-1|whole_chunk|chunk-1|fragment-1",
            )
        ]
    )
    await exporter.append_or_update_fragment_review_rows(
        [
            FragmentReviewRow(
                processed_at="2026-05-20T10:00:00+00:00",
                job_id="job-1",
                region_name="Carrara",
                review_mode="ai_fragment",
                chunk_id="1",
                fragment_id="fragment-1",
                fragment_label="Chunk 1 / Fragment 1",
                parcel_count=2,
                cadastral_addresses="12 Riverwalk Drive\n14 Riverwalk Drive",
                parcel_ids="parcel-1\nparcel-2",
                target_area_description="Selected AI fragment 1 inside chunk 1.",
                ai_summary="Detailed fragment review found green_pool affecting 1 parcel(s).",
                found_features="green_pool",
                affected_parcel_ids="parcel-1",
                affected_addresses="12 Riverwalk Drive",
                ai_score=30,
                ai_confidence=0.82,
                ai_certainty="probable_sign",
                decision_reason="Stage 2 found likely signals for this parcel: green_pool.",
                uncertainty_comment="AI sees likely evidence.",
                source_image_link="https://drive/chunk",
                detailed_review_image_link="https://drive/detail",
                annotated_image_link="https://drive/annotated",
                status="completed",
                idempotency_key="job-1|ai_fragment|1|fragment-1",
            )
        ]
    )
    await exporter.append_or_update_parcel_review_rows(
        [
            ParcelReviewRow(
                processed_at="2026-05-20T10:00:00+00:00",
                job_id="job-1",
                region_name="Carrara",
                review_mode="cadastral_parcel",
                chunk_id="1",
                fragment_id="fragment-1",
                parcel_id="parcel-1",
                address_text="12 Riverwalk Drive, Carrara",
                coordinates="-28.010500,153.360500",
                ai_score=30,
                ai_confidence=0.82,
                ai_certainty="probable_sign",
                final_status="medium priority / human review",
                found_features="green_pool",
                decision_reason="Stage 2 found likely signals for this parcel: green_pool.",
                uncertainty_comment="AI sees likely evidence.",
                source_image_link="https://drive/chunk",
                detailed_review_image_link="https://drive/detail",
                annotated_image_link="https://drive/annotated",
                status="completed",
                idempotency_key="job-1|cadastral_parcel|parcel-1",
            )
        ]
    )

    assert any("ChunkReview!A:X:append" in call[1] for call in _FakeAsyncClient.calls)
    assert any("FragmentReview!A:AA:append" in call[1] for call in _FakeAsyncClient.calls)
    assert any("ParcelReview!A:W:append" in call[1] for call in _FakeAsyncClient.calls)
    assert any("job-1|whole_chunk|chunk-1|fragment-1" in str(call[2].get("json", {})) for call in _FakeAsyncClient.calls)
    assert any("job-1|ai_fragment|1|fragment-1" in str(call[2].get("json", {})) for call in _FakeAsyncClient.calls)
    assert any("job-1|cadastral_parcel|parcel-1" in str(call[2].get("json", {})) for call in _FakeAsyncClient.calls)


@pytest.mark.asyncio
async def test_selected_chunk_lot_plan_exports_to_dedicated_tab(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.result_exporter.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr("src.adapters.spreadsheets.google_sheets.result_exporter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.values_by_range = {
        "SelectedChunkLotPlans!A1:O1": [[]],
        "SelectedChunkLotPlans!A:O": [["region_name", "chunk", "parcel_no", "lot_plan", "address_text", "parcel_id", "status", "priority", "stage1_score", "stage1_confidence", "stage2_result", "drive_image_link", "sheet_link", "notes", "idempotency_key"]],
    }
    _FakeAsyncClient.sheet_names = []
    exporter = GoogleSheetsResultExporter(settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id"))

    await exporter.append_or_update_selected_chunk_lot_plan_rows(
        [
            SelectedChunkLotPlanRow(
                region_name="Carrara",
                chunk="15",
                parcel_no=1,
                lot_plan="1RP100001",
                address_text="12 Riverwalk Drive, Carrara",
                parcel_id="parcel-1",
                drive_image_link="https://drive/source",
                idempotency_key="job-1|selected_chunk_lot_plan|chunk-15|parcel-1",
            )
        ]
    )

    assert any("SelectedChunkLotPlans" in call[1] for call in _FakeAsyncClient.calls)
    assert any("SelectedChunkLotPlans!A:O:append" in call[1] for call in _FakeAsyncClient.calls)
    assert any("job-1|selected_chunk_lot_plan|chunk-15|parcel-1" in str(call[2].get("json", {})) for call in _FakeAsyncClient.calls)

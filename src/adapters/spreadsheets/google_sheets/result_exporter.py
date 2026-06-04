"""Google Sheets result exporter."""
from __future__ import annotations

from collections.abc import Iterable

import google.auth
from google.auth.transport.requests import Request
import httpx

from src.domain.contracts.geo_ports import ResultExporterPort
from src.domain.jobs import (
    ChunkReviewRow,
    FragmentReviewRow,
    ParcelReviewRow,
    SelectedChunkLotPlanRow,
    ResultRow,
    Stage1CandidateRow,
    Stage2ReviewRow,
)

_SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets"
_SHEETS_BASE_URL = "https://sheets.googleapis.com/v4/spreadsheets"

_RESULTS_RANGE = "Results!A:O"
_RESULTS_SHEET = "Results"
_RESULTS_HEADERS = [
    "job_id",
    "region_name",
    "parcel_id",
    "address_text",
    "coordinates",
    "found_features",
    "confidence",
    "score",
    "status",
    "review_stage",
    "candidate_decision",
    "candidate_reason",
    "reason",
    "source_image_link",
    "annotated_image_link",
]

_STAGE1_RANGE = "Stage1Candidates!A:V"
_STAGE1_SHEET = "Stage1Candidates"
_STAGE1_HEADERS = [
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
]

_STAGE2_RANGE = "Stage2Review!A:M"
_STAGE2_SHEET = "Stage2Review"
_STAGE2_HEADERS = [
    "job_id",
    "region_name",
    "parcel_id",
    "address_text",
    "stage1_candidate_signals",
    "stage2_final_signals",
    "ai_certainty",
    "decision_reason",
    "uncertainty_comment",
    "screening_image_link",
    "detailed_review_image_link",
    "annotated_image_link",
    "idempotency_key",
]

_CHUNK_REVIEW_SHEET = "ChunkReview"
_CHUNK_REVIEW_HEADERS = [
    "processed_at",
    "job_id",
    "region_name",
    "review_mode",
    "chunk_id",
    "fragment_id",
    "fragment_label",
    "parcel_count",
    "cadastral_addresses",
    "parcel_ids",
    "ai_summary",
    "found_features",
    "candidate_parcel_count",
    "candidate_addresses",
    "high_priority_count",
    "medium_priority_count",
    "max_ai_score",
    "avg_ai_confidence",
    "map_link",
    "source_image_link",
    "annotated_image_link",
    "status",
    "error_message",
    "idempotency_key",
]

_FRAGMENT_REVIEW_SHEET = "FragmentReview"
_FRAGMENT_REVIEW_HEADERS = [
    "processed_at",
    "job_id",
    "region_name",
    "review_mode",
    "chunk_id",
    "fragment_id",
    "fragment_label",
    "parcel_count",
    "cadastral_addresses",
    "parcel_ids",
    "target_area_description",
    "ai_summary",
    "found_features",
    "affected_parcel_ids",
    "affected_addresses",
    "ai_score",
    "ai_confidence",
    "ai_certainty",
    "decision_reason",
    "uncertainty_comment",
    "map_link",
    "source_image_link",
    "detailed_review_image_link",
    "annotated_image_link",
    "status",
    "error_message",
    "idempotency_key",
]

_PARCEL_REVIEW_SHEET = "ParcelReview"
_PARCEL_REVIEW_HEADERS = [
    "processed_at",
    "job_id",
    "region_name",
    "review_mode",
    "chunk_id",
    "fragment_id",
    "parcel_id",
    "address_text",
    "coordinates",
    "ai_score",
    "ai_confidence",
    "ai_certainty",
    "final_status",
    "found_features",
    "decision_reason",
    "uncertainty_comment",
    "map_link",
    "source_image_link",
    "detailed_review_image_link",
    "annotated_image_link",
    "status",
    "error_message",
    "idempotency_key",
]

_SELECTED_CHUNK_LOT_PLAN_SHEET = "SelectedChunkLotPlans"
_SELECTED_CHUNK_LOT_PLAN_HEADERS = [
    "region_name",
    "chunk",
    "parcel_no",
    "lot_plan",
    "address_text",
    "parcel_id",
    "status",
    "priority",
    "stage1_score",
    "stage1_confidence",
    "stage2_result",
    "drive_image_link",
    "sheet_link",
    "notes",
    "idempotency_key",
]


class GoogleSheetsResultExporter(ResultExporterPort):
    """Append parcel-level rows into Google Sheets result tabs."""

    def __init__(self, *, settings, timeout_s: float = 30.0) -> None:
        self._settings = settings
        self._timeout_s = timeout_s

    async def export_rows(self, rows: list[ResultRow]) -> None:
        await self._append_rows(
            sheet_name=_RESULTS_SHEET,
            header_range="Results!A1:O1",
            data_range=_RESULTS_RANGE,
            headers=_RESULTS_HEADERS,
            values=list(_rows_to_values(rows)),
        )

    async def export_stage1_candidates(self, rows: list[Stage1CandidateRow]) -> None:
        await self.append_stage1_candidates(rows)

    async def append_stage1_candidates(self, rows: list[Stage1CandidateRow]) -> list[int]:
        spreadsheet_id = self._spreadsheet_id()
        if not rows:
            return []

        token = self._load_access_token()
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            await self._ensure_sheet_and_headers(
                client=client,
                spreadsheet_id=spreadsheet_id,
                token=token,
                sheet_name=_STAGE1_SHEET,
                header_range="Stage1Candidates!A1:V1",
                headers=_STAGE1_HEADERS,
            )
            existing_values = await self._fetch_range_values(
                client=client,
                spreadsheet_id=spreadsheet_id,
                token=token,
                range_name=_STAGE1_RANGE,
            )
            existing_row_numbers = _index_existing_rows_by_idempotency(
                values=existing_values,
                idempotency_column=_STAGE1_HEADERS.index("idempotency_key"),
            )
            rows_to_append: list[list[str | int | float]] = []
            updates = []
            resolved_row_numbers: list[int] = []
            for row in rows:
                idempotency_key = str(row.idempotency_key or "").strip()
                if not idempotency_key:
                    raise ValueError("Stage 1 candidate row is missing idempotency_key")
                existing_row_number = existing_row_numbers.get(idempotency_key)
                if existing_row_number is None:
                    rows_to_append.append(_stage1_row_to_values(row))
                    resolved_row_numbers.append(-1)
                    continue
                updates.append(
                    {
                        "range": f"Stage1Candidates!A{existing_row_number}:V{existing_row_number}",
                        "values": [_stage1_row_to_values(row.model_copy(update={"sheet_row_number": existing_row_number}))],
                    }
                )
                resolved_row_numbers.append(existing_row_number)
            appended_row_numbers: list[int] = []
            if rows_to_append:
                response = await client.post(
                    f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values/{_STAGE1_RANGE}:append",
                    headers={"Authorization": f"Bearer {token}"},
                    params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
                    json={"values": rows_to_append},
                )
                response.raise_for_status()
                appended_row_numbers = _extract_appended_row_numbers(response.json(), len(rows_to_append))
            if updates:
                response = await client.post(
                    f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values:batchUpdate",
                    headers={"Authorization": f"Bearer {token}"},
                    params={"valueInputOption": "RAW"},
                    json={"data": updates, "valueInputOption": "RAW"},
                )
                response.raise_for_status()
        appended_iter = iter(appended_row_numbers)
        return [next(appended_iter) if row_number < 0 else row_number for row_number in resolved_row_numbers]

    async def update_stage1_candidates(self, rows: list[Stage1CandidateRow]) -> None:
        spreadsheet_id = self._spreadsheet_id()
        if not rows:
            return

        token = self._load_access_token()
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            await self._ensure_sheet_and_headers(
                client=client,
                spreadsheet_id=spreadsheet_id,
                token=token,
                sheet_name=_STAGE1_SHEET,
                header_range="Stage1Candidates!A1:V1",
                headers=_STAGE1_HEADERS,
            )
            data = []
            for row in rows:
                if row.sheet_row_number is None:
                    raise ValueError("Stage 1 candidate row number is required for update")
                data.append(
                    {
                        "range": f"Stage1Candidates!A{row.sheet_row_number}:V{row.sheet_row_number}",
                        "values": [_stage1_row_to_values(row)],
                    }
                )
            response = await client.post(
                f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values:batchUpdate",
                headers={"Authorization": f"Bearer {token}"},
                params={"valueInputOption": "RAW"},
                json={"data": data, "valueInputOption": "RAW"},
            )
            response.raise_for_status()

    async def export_stage2_reviews(self, rows: list[Stage2ReviewRow]) -> None:
        await self._append_or_update_review_rows(
            sheet_name=_STAGE2_SHEET,
            headers=_STAGE2_HEADERS,
            row_values=list(_stage2_rows_to_values(rows)),
            idempotency_column=_STAGE2_HEADERS.index("idempotency_key"),
        )

    async def append_or_update_chunk_review_rows(self, rows: list[ChunkReviewRow]) -> None:
        await self._append_or_update_review_rows(
            sheet_name=_CHUNK_REVIEW_SHEET,
            headers=_CHUNK_REVIEW_HEADERS,
            row_values=list(_chunk_review_rows_to_values(rows)),
            idempotency_column=_CHUNK_REVIEW_HEADERS.index("idempotency_key"),
        )

    async def append_or_update_fragment_review_rows(self, rows: list[FragmentReviewRow]) -> None:
        await self._append_or_update_review_rows(
            sheet_name=_FRAGMENT_REVIEW_SHEET,
            headers=_FRAGMENT_REVIEW_HEADERS,
            row_values=list(_fragment_review_rows_to_values(rows)),
            idempotency_column=_FRAGMENT_REVIEW_HEADERS.index("idempotency_key"),
        )

    async def append_or_update_parcel_review_rows(self, rows: list[ParcelReviewRow]) -> None:
        await self._append_or_update_review_rows(
            sheet_name=_PARCEL_REVIEW_SHEET,
            headers=_PARCEL_REVIEW_HEADERS,
            row_values=list(_parcel_review_rows_to_values(rows)),
            idempotency_column=_PARCEL_REVIEW_HEADERS.index("idempotency_key"),
        )

    async def append_or_update_selected_chunk_lot_plan_rows(self, rows: list[SelectedChunkLotPlanRow]) -> None:
        resolved_rows = [
            row if str(row.sheet_link or "").strip() else row.model_copy(update={"sheet_link": self._spreadsheet_url()})
            for row in rows
        ]
        await self._append_or_update_review_rows(
            sheet_name=_SELECTED_CHUNK_LOT_PLAN_SHEET,
            headers=_SELECTED_CHUNK_LOT_PLAN_HEADERS,
            row_values=list(_selected_chunk_lot_plan_rows_to_values(resolved_rows)),
            idempotency_column=_SELECTED_CHUNK_LOT_PLAN_HEADERS.index("idempotency_key"),
        )

    async def _append_rows(
        self,
        *,
        sheet_name: str,
        header_range: str,
        data_range: str,
        headers: list[str],
        values: list[list[str | int | float]],
    ) -> None:
        spreadsheet_id = self._spreadsheet_id()
        if not values:
            return

        token = self._load_access_token()
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            await self._ensure_sheet_and_headers(
                client=client,
                spreadsheet_id=spreadsheet_id,
                token=token,
                sheet_name=sheet_name,
                header_range=header_range,
                headers=headers,
            )
            response = await client.post(
                f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values/{data_range}:append",
                headers={"Authorization": f"Bearer {token}"},
                params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
                json={"values": values},
            )
            response.raise_for_status()

    async def _append_or_update_review_rows(
        self,
        *,
        sheet_name: str,
        headers: list[str],
        row_values: list[list[str | int | float]],
        idempotency_column: int,
    ) -> None:
        spreadsheet_id = self._spreadsheet_id()
        if not row_values:
            return

        token = self._load_access_token()
        header_range = f"{sheet_name}!A1:{_column_letter(len(headers))}1"
        data_range = f"{sheet_name}!A:{_column_letter(len(headers))}"
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            await self._ensure_sheet_and_headers(
                client=client,
                spreadsheet_id=spreadsheet_id,
                token=token,
                sheet_name=sheet_name,
                header_range=header_range,
                headers=headers,
            )
            existing_values = await self._fetch_range_values(
                client=client,
                spreadsheet_id=spreadsheet_id,
                token=token,
                range_name=data_range,
            )
            existing_row_numbers = _index_existing_rows_by_idempotency(
                values=existing_values,
                idempotency_column=idempotency_column,
            )
            rows_to_append: list[list[str | int | float]] = []
            updates = []
            for row in row_values:
                idempotency_key = str(row[idempotency_column] or "").strip()
                if not idempotency_key:
                    raise ValueError(f"{sheet_name} row is missing idempotency_key")
                existing_row_number = existing_row_numbers.get(idempotency_key)
                if existing_row_number is None:
                    rows_to_append.append(row)
                    continue
                updates.append(
                    {
                        "range": f"{sheet_name}!A{existing_row_number}:{_column_letter(len(headers))}{existing_row_number}",
                        "values": [row],
                    }
                )
            if rows_to_append:
                response = await client.post(
                    f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values/{data_range}:append",
                    headers={"Authorization": f"Bearer {token}"},
                    params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
                    json={"values": rows_to_append},
                )
                response.raise_for_status()
            if updates:
                response = await client.post(
                    f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values:batchUpdate",
                    headers={"Authorization": f"Bearer {token}"},
                    params={"valueInputOption": "RAW"},
                    json={"data": updates, "valueInputOption": "RAW"},
                )
                response.raise_for_status()

    def _spreadsheet_id(self) -> str:
        spreadsheet_id = str(self._settings.google_sheets_spreadsheet_id or "").strip()
        if not spreadsheet_id:
            raise ValueError("Google Sheets spreadsheet id is not configured")
        return spreadsheet_id

    def _spreadsheet_url(self) -> str:
        return f"https://docs.google.com/spreadsheets/d/{self._spreadsheet_id()}"

    async def _ensure_sheet_and_headers(
        self,
        *,
        client: httpx.AsyncClient,
        spreadsheet_id: str,
        token: str,
        sheet_name: str,
        header_range: str,
        headers: list[str],
    ) -> None:
        sheet_names = await self._fetch_sheet_names(
            client=client,
            spreadsheet_id=spreadsheet_id,
            token=token,
        )
        if sheet_name not in sheet_names:
            await self._create_sheet(
                client=client,
                spreadsheet_id=spreadsheet_id,
                token=token,
                sheet_name=sheet_name,
            )
        current_headers = await self._fetch_range_values(
            client=client,
            spreadsheet_id=spreadsheet_id,
            token=token,
            range_name=header_range,
        )
        if not current_headers or current_headers[0] != headers:
            await self._write_headers(
                client=client,
                spreadsheet_id=spreadsheet_id,
                token=token,
                header_range=header_range,
                headers=headers,
            )

    async def _fetch_sheet_names(
        self,
        *,
        client: httpx.AsyncClient,
        spreadsheet_id: str,
        token: str,
    ) -> set[str]:
        response = await client.get(
            f"{_SHEETS_BASE_URL}/{spreadsheet_id}",
            headers={"Authorization": f"Bearer {token}"},
            params={"fields": "sheets(properties(title))"},
        )
        response.raise_for_status()
        payload = response.json()
        return {
            str(sheet.get("properties", {}).get("title") or "").strip()
            for sheet in payload.get("sheets", [])
            if str(sheet.get("properties", {}).get("title") or "").strip()
        }

    async def _create_sheet(
        self,
        *,
        client: httpx.AsyncClient,
        spreadsheet_id: str,
        token: str,
        sheet_name: str,
    ) -> None:
        response = await client.post(
            f"{_SHEETS_BASE_URL}/{spreadsheet_id}:batchUpdate",
            headers={"Authorization": f"Bearer {token}"},
            json={"requests": [{"addSheet": {"properties": {"title": sheet_name}}}]},
        )
        response.raise_for_status()

    async def _fetch_range_values(
        self,
        *,
        client: httpx.AsyncClient,
        spreadsheet_id: str,
        token: str,
        range_name: str,
    ) -> list[list[str]]:
        response = await client.get(
            f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values/{range_name}",
            headers={"Authorization": f"Bearer {token}"},
            params={},
        )
        response.raise_for_status()
        payload = response.json()
        values = payload.get("values", [])
        if not isinstance(values, list):
            return []
        normalized: list[list[str]] = []
        for row in values:
            if not isinstance(row, list):
                continue
            normalized.append([str(item) for item in row])
        return normalized

    async def _write_headers(
        self,
        *,
        client: httpx.AsyncClient,
        spreadsheet_id: str,
        token: str,
        header_range: str,
        headers: list[str],
    ) -> None:
        response = await client.put(
            f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values/{header_range}",
            headers={"Authorization": f"Bearer {token}"},
            params={"valueInputOption": "RAW"},
            json={"values": [headers]},
        )
        response.raise_for_status()

    @staticmethod
    def _load_access_token() -> str:
        credentials, _project_id = google.auth.default(scopes=[_SHEETS_SCOPE])
        credentials.refresh(Request())
        token = str(credentials.token or "").strip()
        if not token:
            raise ValueError("Google Sheets credentials refresh did not return an access token")
        return token


def _rows_to_values(rows: Iterable[ResultRow]) -> Iterable[list[str | int | float]]:
    for row in rows:
        yield [
            row.job_id,
            row.region_name,
            row.parcel_id,
            row.address_text,
            row.coordinates,
            row.found_features,
            row.confidence,
            row.score,
            row.status,
            row.review_stage,
            row.candidate_decision,
            row.candidate_reason,
            row.reason,
            row.source_image_link or "",
            row.annotated_image_link or "",
        ]


def _stage1_rows_to_values(rows: Iterable[Stage1CandidateRow]) -> Iterable[list[str | int | float]]:
    for row in rows:
        yield _stage1_row_to_values(row)


def _stage1_row_to_values(row: Stage1CandidateRow) -> list[str | int | float]:
    return [
        row.job_id,
        row.region_name,
        row.chunk_id or "",
        row.fragment_id or "",
        row.parcel_id,
        row.address_text,
        row.coordinates or "",
        row.ai_score if row.ai_score is not None else "",
        row.ai_confidence if row.ai_confidence is not None else "",
        row.found_features or "",
        row.reason or "",
        row.stage1_candidate_signals,
        row.stage1_candidate_reason,
        row.screening_confidence,
        row.status,
        row.screening_image_status,
        row.screening_image_link or "",
        row.screening_image_error or "",
        row.stage2_status,
        row.created_at or "",
        row.updated_at or "",
        row.idempotency_key or "",
    ]


def _stage2_rows_to_values(rows: Iterable[Stage2ReviewRow]) -> Iterable[list[str | int | float]]:
    for row in rows:
        yield [
            row.job_id,
            row.region_name,
            row.parcel_id,
            row.address_text,
            row.stage1_candidate_signals,
            row.stage2_final_signals,
            row.ai_certainty,
            row.decision_reason,
            row.uncertainty_comment,
            row.screening_image_link or "",
            row.detailed_review_image_link or "",
            row.annotated_image_link or "",
            row.idempotency_key,
        ]


def _chunk_review_rows_to_values(rows: Iterable[ChunkReviewRow]) -> Iterable[list[str | int | float]]:
    for row in rows:
        yield [
            row.processed_at,
            row.job_id,
            row.region_name,
            row.review_mode,
            row.chunk_id,
            row.fragment_id,
            row.fragment_label,
            row.parcel_count,
            row.cadastral_addresses,
            row.parcel_ids,
            row.ai_summary,
            row.found_features,
            row.candidate_parcel_count,
            row.candidate_addresses,
            row.high_priority_count,
            row.medium_priority_count,
            row.max_ai_score,
            row.avg_ai_confidence,
            row.map_link or "",
            row.source_image_link or "",
            row.annotated_image_link or "",
            row.status,
            row.error_message,
            row.idempotency_key,
        ]


def _fragment_review_rows_to_values(rows: Iterable[FragmentReviewRow]) -> Iterable[list[str | int | float]]:
    for row in rows:
        yield [
            row.processed_at,
            row.job_id,
            row.region_name,
            row.review_mode,
            row.chunk_id,
            row.fragment_id,
            row.fragment_label,
            row.parcel_count,
            row.cadastral_addresses,
            row.parcel_ids,
            row.target_area_description,
            row.ai_summary,
            row.found_features,
            row.affected_parcel_ids,
            row.affected_addresses,
            row.ai_score,
            row.ai_confidence,
            row.ai_certainty,
            row.decision_reason,
            row.uncertainty_comment,
            row.map_link or "",
            row.source_image_link or "",
            row.detailed_review_image_link or "",
            row.annotated_image_link or "",
            row.status,
            row.error_message,
            row.idempotency_key,
        ]


def _parcel_review_rows_to_values(rows: Iterable[ParcelReviewRow]) -> Iterable[list[str | int | float]]:
    for row in rows:
        yield [
            row.processed_at,
            row.job_id,
            row.region_name,
            row.review_mode,
            row.chunk_id,
            row.fragment_id,
            row.parcel_id,
            row.address_text,
            row.coordinates,
            row.ai_score,
            row.ai_confidence,
            row.ai_certainty,
            row.final_status,
            row.found_features,
            row.decision_reason,
            row.uncertainty_comment,
            row.map_link or "",
            row.source_image_link or "",
            row.detailed_review_image_link or "",
            row.annotated_image_link or "",
            row.status,
            row.error_message,
            row.idempotency_key,
        ]


def _selected_chunk_lot_plan_rows_to_values(
    rows: Iterable[SelectedChunkLotPlanRow],
) -> Iterable[list[str | int | float]]:
    for row in rows:
        yield [
            row.region_name,
            row.chunk,
            row.parcel_no,
            row.lot_plan,
            row.address_text,
            row.parcel_id,
            row.status,
            row.priority,
            row.stage1_score if row.stage1_score is not None else "",
            row.stage1_confidence if row.stage1_confidence is not None else "",
            row.stage2_result,
            row.drive_image_link or "",
            row.sheet_link or "",
            row.notes,
            row.idempotency_key,
        ]


def _extract_appended_row_numbers(payload: dict, row_count: int) -> list[int]:
    updated_range = str(payload.get("updates", {}).get("updatedRange") or "")
    if not updated_range:
        return []
    try:
        range_part = updated_range.split("!", 1)[1]
        start_ref, end_ref = range_part.split(":")
        start_row = int("".join(ch for ch in start_ref if ch.isdigit()))
        end_row = int("".join(ch for ch in end_ref if ch.isdigit()))
        if end_row >= start_row:
            return list(range(start_row, end_row + 1))
    except Exception:  # noqa: BLE001
        pass
    return list(range(1, row_count + 1))


def _column_letter(column_index: int) -> str:
    result = ""
    index = column_index
    while index > 0:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def _index_existing_rows_by_idempotency(*, values: list[list[str]], idempotency_column: int) -> dict[str, int]:
    existing: dict[str, int] = {}
    for offset, row in enumerate(values[1:], start=2):
        if idempotency_column >= len(row):
            continue
        idempotency_key = str(row[idempotency_column] or "").strip()
        if not idempotency_key:
            continue
        existing[idempotency_key] = offset
    return existing

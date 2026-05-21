"""Read-only Google Sheets provider for result export settings."""
from __future__ import annotations

import logging

import google.auth
from google.auth.transport.requests import Request
import httpx

from src.domain.contracts.geo_ports import ResultExportSettingsProviderPort
from src.use_cases.result_export.localization import normalize_export_language

_SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"
_SHEETS_BASE_URL = "https://sheets.googleapis.com/v4/spreadsheets"

logger = logging.getLogger(__name__)


class GoogleSheetsResultExportSettingsProvider(ResultExportSettingsProviderPort):
    """Load result-export presentation settings from Google Sheets."""

    def __init__(self, *, settings, timeout_s: float = 30.0) -> None:
        self._settings = settings
        self._timeout_s = timeout_s

    async def load_language(self) -> str:
        spreadsheet_id = str(self._settings.google_sheets_spreadsheet_id or "").strip()
        fallback_language = normalize_export_language(getattr(self._settings, "result_export_language", "ru"))
        if not spreadsheet_id:
            return fallback_language

        try:
            token = self._load_access_token()
            async with httpx.AsyncClient(timeout=self._timeout_s) as client:
                rows = await self._get_values(client, spreadsheet_id, "SystemSettings!A:B", token)
            return self._parse_language(rows, fallback_language=fallback_language)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in {400, 404}:
                raise
            logger.warning(
                "google_sheets_system_settings_missing_or_invalid",
                extra={
                    "task": "result_export_settings",
                    "status": "fallback",
                    "sheet_range": "SystemSettings!A:B",
                    "fallback_language": fallback_language,
                    "http_status_code": exc.response.status_code,
                },
            )
            return fallback_language

    async def _get_values(self, client: httpx.AsyncClient, spreadsheet_id: str, value_range: str, token: str) -> list[list[str]]:
        response = await client.get(
            f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values/{value_range}",
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        payload = response.json()
        values = payload.get("values") if isinstance(payload, dict) else None
        if not isinstance(values, list):
            return []
        return [[str(cell) for cell in row] for row in values if isinstance(row, list)]

    @staticmethod
    def _parse_language(rows: list[list[str]], *, fallback_language: str) -> str:
        for row in rows[1:]:
            if len(row) < 2:
                continue
            key = row[0].strip().lower()
            value = row[1].strip()
            if key == "result_export_language" and value:
                return normalize_export_language(value)
        return fallback_language

    @staticmethod
    def _load_access_token() -> str:
        credentials, _project_id = google.auth.default(scopes=[_SHEETS_SCOPE])
        credentials.refresh(Request())
        token = str(credentials.token or "").strip()
        if not token:
            raise ValueError("Google Sheets credentials refresh did not return an access token")
        return token

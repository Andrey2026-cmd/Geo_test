"""Google Sheets scoring config provider."""
from __future__ import annotations

import google.auth
from google.auth.transport.requests import Request
import httpx

from src.domain.contracts.geo_ports import ScoringSettingsProviderPort
from src.domain.scoring import ScoringConfig, ScoringRule

_SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"
_SHEETS_BASE_URL = "https://sheets.googleapis.com/v4/spreadsheets"


class GoogleSheetsScoringConfigProvider(ScoringSettingsProviderPort):
    """Load backend-owned scoring settings from Google Sheets."""

    def __init__(self, *, settings, timeout_s: float = 30.0) -> None:
        self._settings = settings
        self._timeout_s = timeout_s

    async def load_config(self) -> ScoringConfig:
        spreadsheet_id = str(self._settings.google_sheets_spreadsheet_id or "").strip()
        if not spreadsheet_id:
            raise ValueError("Google Sheets spreadsheet id is not configured")

        token = self._load_access_token()
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            rules_rows = await self._get_values(client, spreadsheet_id, "ScoringRules!A:D", token)
            threshold_rows = await self._get_values(client, spreadsheet_id, "PriorityThresholds!A:B", token)
        rules = self._parse_rules(rules_rows)
        thresholds = self._parse_thresholds(threshold_rows)
        return ScoringConfig(
            rules=rules,
            high_priority_threshold=thresholds["high_priority_threshold"],
            medium_priority_threshold=thresholds["medium_priority_threshold"],
        )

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
    def _parse_rules(rows: list[list[str]]) -> list[ScoringRule]:
        if len(rows) < 2:
            raise ValueError("ScoringRules is empty")
        headers = [header.strip() for header in rows[0]]
        rules: list[ScoringRule] = []
        for row in rows[1:]:
            mapped = _row_to_dict(headers, row)
            if not mapped.get("feature_key") or not _parse_bool(mapped.get("enabled", "true")):
                continue
            rules.append(
                ScoringRule(
                    feature_key=mapped["feature_key"],
                    weight=int(mapped.get("weight", "0")),
                    enabled=True,
                    minimum_confidence=float(mapped.get("minimum_confidence", "0")),
                )
            )
        if not rules:
            raise ValueError("ScoringRules has no enabled rows")
        return rules

    @staticmethod
    def _parse_thresholds(rows: list[list[str]]) -> dict[str, int]:
        if len(rows) < 2:
            raise ValueError("PriorityThresholds is empty")
        thresholds: dict[str, int] = {}
        for row in rows[1:]:
            if len(row) < 2:
                continue
            key = row[0].strip()
            value = row[1].strip()
            if not key or not value:
                continue
            thresholds[key] = int(value)
        if "high_priority_threshold" not in thresholds or "medium_priority_threshold" not in thresholds:
            raise ValueError("PriorityThresholds is missing required keys")
        return thresholds

    @staticmethod
    def _load_access_token() -> str:
        credentials, _project_id = google.auth.default(scopes=[_SHEETS_SCOPE])
        credentials.refresh(Request())
        token = str(credentials.token or "").strip()
        if not token:
            raise ValueError("Google Sheets credentials refresh did not return an access token")
        return token


def _row_to_dict(headers: list[str], row: list[str]) -> dict[str, str]:
    mapped: dict[str, str] = {}
    for index, header in enumerate(headers):
        if not header:
            continue
        mapped[header] = row[index].strip() if index < len(row) else ""
    return mapped


def _parse_bool(value: str) -> bool:
    return str(value).strip().lower() not in {"", "0", "false", "no", "off"}

"""Support helpers for Google Sheets vision prompt configuration loading."""
from __future__ import annotations

from typing import Any

import google.auth
from google.auth.transport.requests import Request
import httpx

from src.domain.vision_config import VisionFeatureCatalogEntry, VisionPromptConfig

_SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"
_SHEETS_BASE_URL = "https://sheets.googleapis.com/v4/spreadsheets"


async def get_sheet_values(
    *,
    client: httpx.AsyncClient,
    spreadsheet_id: str,
    value_range: str,
    token: str,
) -> list[list[str]]:
    """Read one Google Sheets range and normalize it into string rows."""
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


def load_access_token() -> str:
    """Load a short-lived Google Sheets access token from ambient credentials."""
    credentials, _project_id = google.auth.default(scopes=[_SHEETS_SCOPE])
    credentials.refresh(Request())
    token = str(credentials.token or "").strip()
    if not token:
        raise ValueError("Google Sheets credentials refresh did not return an access token")
    return token


def build_vision_prompt_config(
    *,
    feature_rows: list[list[str]],
) -> VisionPromptConfig:
    """Build the runtime vision prompt config from raw sheet rows."""
    features = parse_features(feature_rows)
    return VisionPromptConfig(features=features)


def parse_features(rows: list[list[str]]) -> list[VisionFeatureCatalogEntry]:
    """Parse enabled feature catalog entries from VisionFeatureCatalog rows."""
    if len(rows) < 2:
        raise ValueError("VisionFeatureCatalog is empty")
    headers = [header.strip() for header in rows[0]]
    required_columns = {
        "feature_key",
        "feature_label",
        "category",
        "enabled",
        "stage1_enabled",
        "stage2_enabled",
        "prompt_description",
        "examples",
        "negative_examples",
        "annotation_label",
        "score_weight",
        "min_confidence",
    }
    missing = sorted(column for column in required_columns if column not in headers)
    if missing:
        raise ValueError(f"VisionFeatureCatalog is missing required columns: {', '.join(missing)}")
    features: list[VisionFeatureCatalogEntry] = []
    for row in rows[1:]:
        mapped = row_to_dict(headers, row)
        features.append(
            VisionFeatureCatalogEntry(
                feature_key=mapped["feature_key"],
                feature_label=mapped["feature_label"],
                category=mapped["category"],
                enabled=parse_bool(mapped.get("enabled", "true")),
                prompt_description=mapped["prompt_description"],
                examples=mapped.get("examples", ""),
                negative_examples=mapped.get("negative_examples", ""),
                annotation_label=mapped.get("annotation_label", mapped["feature_label"]),
                score_weight=int(round(parse_float(mapped.get("score_weight", "0")))),
                min_confidence=parse_float(mapped.get("min_confidence", "0")),
                stage1_enabled=parse_bool(mapped.get("stage1_enabled", "false")),
                stage2_enabled=parse_bool(mapped.get("stage2_enabled", "false")),
            )
        )
    if not features:
        raise ValueError("VisionFeatureCatalog has no enabled features")
    return features


def row_to_dict(headers: list[str], row: list[str]) -> dict[str, str]:
    """Map a row to header-keyed string values."""
    mapped: dict[str, str] = {}
    for index, header in enumerate(headers):
        if not header:
            continue
        mapped[header] = row[index].strip() if index < len(row) else ""
    return mapped


def parse_bool(value: str) -> bool:
    """Parse a Sheets-config boolean using permissive operational semantics."""
    return str(value).strip().lower() not in {"", "0", "false", "no", "off"}


def parse_float(value: str) -> float:
    """Parse a Sheets-config float from either dot or comma decimal notation."""
    normalized = str(value).strip().replace(" ", "")
    if not normalized:
        return 0.0
    normalized = normalized.replace(",", ".")
    return float(normalized)

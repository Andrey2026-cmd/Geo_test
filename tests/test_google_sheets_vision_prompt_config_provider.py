from types import SimpleNamespace

import pytest

from src.adapters.spreadsheets.google_sheets.vision_prompt_config_provider import GoogleSheetsVisionPromptConfigProvider
from src.adapters.spreadsheets.google_sheets.vision_prompt_config_provider_support import parse_bool, parse_float, row_to_dict


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _FakeAsyncClient:
    responses: list[_FakeResponse] = []
    urls: list[str] = []

    def __init__(self, *args, **kwargs) -> None:
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def get(self, url: str, headers: dict) -> _FakeResponse:
        self.urls.append(url)
        return self.responses.pop(0)


class _FakeCredentials:
    def __init__(self) -> None:
        self.token = "sheet-token"

    def refresh(self, request) -> None:
        self.token = "sheet-token"


@pytest.mark.asyncio
async def test_load_config_reads_and_validates_tabs(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.vision_prompt_config_provider_support.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.vision_prompt_config_provider.httpx.AsyncClient",
        _FakeAsyncClient,
    )
    _FakeAsyncClient.urls = []
    _FakeAsyncClient.responses = [
        _FakeResponse(
            {
                "values": [
                    [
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
                    ],
                    [
                        "broken_fence",
                        "Broken fence",
                        "maintenance",
                        "true",
                        "true",
                        "false",
                        "Look for visibly damaged or collapsed fencing.",
                        "Collapsed fence panels",
                        "Healthy boundary fence",
                        "Broken fence",
                        "12",
                        "0.7",
                    ],
                ]
            }
        ),
    ]
    provider = GoogleSheetsVisionPromptConfigProvider(
        settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id")
    )

    config = await provider.load_config()

    assert config.features[0].feature_key == "broken_fence"
    assert config.features[0].category == "maintenance"
    assert config.features[0].stage1_enabled is True
    assert config.features[0].stage2_enabled is False
    assert config.system_instruction == ""
    assert config.rules == []
    assert len(_FakeAsyncClient.urls) == 1


@pytest.mark.asyncio
async def test_load_config_uses_cached_value_within_ttl(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.vision_prompt_config_provider_support.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.vision_prompt_config_provider.httpx.AsyncClient",
        _FakeAsyncClient,
    )
    _FakeAsyncClient.urls = []
    _FakeAsyncClient.responses = [
        _FakeResponse(
            {
                "values": [
                    [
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
                    ],
                    [
                        "broken_fence",
                        "Broken fence",
                        "maintenance",
                        "true",
                        "true",
                        "false",
                        "Look for visibly damaged or collapsed fencing.",
                        "Collapsed fence panels",
                        "Healthy boundary fence",
                        "Broken fence",
                        "12",
                        "0.7",
                    ],
                ]
            }
        ),
    ]
    provider = GoogleSheetsVisionPromptConfigProvider(
        settings=SimpleNamespace(
            google_sheets_spreadsheet_id="sheet-id",
            vision_prompt_cache_ttl_seconds=300,
        )
    )

    first = await provider.load_config()
    second = await provider.load_config()

    assert first is second
    assert len(_FakeAsyncClient.urls) == 1


@pytest.mark.asyncio
async def test_load_config_rejects_missing_stage_columns(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.vision_prompt_config_provider_support.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.vision_prompt_config_provider.httpx.AsyncClient",
        _FakeAsyncClient,
    )
    _FakeAsyncClient.urls = []
    _FakeAsyncClient.responses = [
        _FakeResponse(
            {
                "values": [
                    [
                        "feature_key",
                        "feature_label",
                        "category",
                        "enabled",
                        "prompt_description",
                        "examples",
                        "negative_examples",
                        "annotation_label",
                        "score_weight",
                        "min_confidence",
                    ],
                    [
                        "broken_fence",
                        "Broken fence",
                        "maintenance",
                        "true",
                        "Look for visibly damaged or collapsed fencing.",
                        "Collapsed fence panels",
                        "Healthy boundary fence",
                        "Broken fence",
                        "12",
                        "0.7",
                    ],
                ]
            }
        ),
    ]
    provider = GoogleSheetsVisionPromptConfigProvider(
        settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id")
    )

    with pytest.raises(ValueError, match="stage1_enabled"):
        await provider.load_config()


@pytest.mark.asyncio
async def test_load_config_parses_comma_decimal_numeric_values(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.vision_prompt_config_provider_support.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.vision_prompt_config_provider.httpx.AsyncClient",
        _FakeAsyncClient,
    )
    _FakeAsyncClient.urls = []
    _FakeAsyncClient.responses = [
        _FakeResponse(
            {
                "values": [
                    [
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
                    ],
                    [
                        "broken_fence",
                        "Broken fence",
                        "maintenance",
                        "true",
                        "true",
                        "true",
                        "Look for visibly damaged or collapsed fencing.",
                        "Collapsed fence panels",
                        "Healthy boundary fence",
                        "Broken fence",
                        "12,0",
                        "0,75",
                    ],
                ]
            }
        ),
    ]
    provider = GoogleSheetsVisionPromptConfigProvider(
        settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id")
    )

    config = await provider.load_config()

    assert config.features[0].score_weight == 12
    assert config.features[0].min_confidence == pytest.approx(0.75)


def test_row_to_dict_and_parse_bool_follow_operational_config_rules() -> None:
    mapped = row_to_dict(["enabled", "feature_key"], ["off", "broken_fence"])

    assert mapped == {"enabled": "off", "feature_key": "broken_fence"}
    assert parse_bool("true") is True
    assert parse_bool("YES") is True
    assert parse_bool("0") is False
    assert parse_bool("off") is False


def test_parse_float_accepts_comma_and_dot_decimal_notation() -> None:
    assert parse_float("0.75") == pytest.approx(0.75)
    assert parse_float("0,75") == pytest.approx(0.75)
    assert parse_float(" 12,0 ") == pytest.approx(12.0)

from types import SimpleNamespace

import pytest

from src.adapters.spreadsheets.google_sheets.scoring_config_provider import GoogleSheetsScoringConfigProvider


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _FakeAsyncClient:
    responses: list[_FakeResponse] = []

    def __init__(self, *args, **kwargs) -> None:
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def get(self, url: str, headers: dict) -> _FakeResponse:
        return self.responses.pop(0)


class _FakeCredentials:
    def __init__(self) -> None:
        self.token = "sheet-token"

    def refresh(self, request) -> None:
        self.token = "sheet-token"


@pytest.mark.asyncio
async def test_load_scoring_config_reads_rules_and_thresholds(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.scoring_config_provider.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.scoring_config_provider.httpx.AsyncClient",
        _FakeAsyncClient,
    )
    _FakeAsyncClient.responses = [
        _FakeResponse(
            {
                "values": [
                    ["feature_key", "weight", "enabled", "minimum_confidence"],
                    ["green_pool", "30", "true", "0.7"],
                    ["junk", "20", "true", "0.6"],
                ]
            }
        ),
        _FakeResponse(
            {
                "values": [
                    ["key", "value"],
                    ["high_priority_threshold", "50"],
                    ["medium_priority_threshold", "20"],
                ]
            }
        ),
    ]
    provider = GoogleSheetsScoringConfigProvider(settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id"))

    config = await provider.load_config()

    assert config.high_priority_threshold == 50
    assert config.medium_priority_threshold == 20
    assert config.rules[0].feature_key == "green_pool"

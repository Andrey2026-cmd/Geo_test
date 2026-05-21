from types import SimpleNamespace

import pytest

from src.adapters.spreadsheets.google_sheets.result_export_settings_provider import (
    GoogleSheetsResultExportSettingsProvider,
)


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
async def test_load_language_reads_system_settings_tab(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.result_export_settings_provider.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.result_export_settings_provider.httpx.AsyncClient",
        _FakeAsyncClient,
    )
    _FakeAsyncClient.responses = [
        _FakeResponse(
            {
                "values": [
                    ["key", "value"],
                    ["result_export_language", "en"],
                ]
            }
        )
    ]
    provider = GoogleSheetsResultExportSettingsProvider(
        settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id", result_export_language="ru")
    )

    language = await provider.load_language()

    assert language == "en"


@pytest.mark.asyncio
async def test_load_language_falls_back_to_settings_default_when_key_missing(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.result_export_settings_provider.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr(
        "src.adapters.spreadsheets.google_sheets.result_export_settings_provider.httpx.AsyncClient",
        _FakeAsyncClient,
    )
    _FakeAsyncClient.responses = [
        _FakeResponse(
            {
                "values": [
                    ["key", "value"],
                    ["unrelated_setting", "123"],
                ]
            }
        )
    ]
    provider = GoogleSheetsResultExportSettingsProvider(
        settings=SimpleNamespace(google_sheets_spreadsheet_id="sheet-id", result_export_language="ru")
    )

    language = await provider.load_language()

    assert language == "ru"

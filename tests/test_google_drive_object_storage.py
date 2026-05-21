import json
from types import SimpleNamespace

import pytest

from src.adapters.storage.google_drive.drive_storage_adapter import GoogleDriveObjectStorageAdapter


class _FakeCredentials:
    def __init__(self) -> None:
        self.token = "access-token"

    def refresh(self, request) -> None:
        self.token = "access-token"


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _FakeAsyncClient:
    call = None
    calls = []

    def __init__(self, *args, **kwargs) -> None:
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def get(self, url: str, params: dict, headers: dict) -> _FakeResponse:
        self.__class__.calls.append({"method": "GET", "url": url, "params": params, "headers": headers})
        return _FakeResponse({"files": []})

    async def post(self, url: str, content: bytes | None = None, headers: dict | None = None, json: dict | None = None) -> _FakeResponse:
        self.__class__.calls.append({"method": "POST", "url": url, "content": content, "headers": headers, "json": json})
        if json is not None and json.get("mimeType") == "application/vnd.google-apps.folder":
            return _FakeResponse({"id": f"folder-{json['name']}"})
        self.__class__.call = {"url": url, "content": content, "headers": headers}
        return _FakeResponse({"id": "file-123", "webViewLink": "https://drive.google.com/file/d/file-123/view"})


@pytest.mark.asyncio
async def test_store_bytes_uploads_multipart_drive_file(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.storage.google_drive.drive_storage_adapter.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr("src.adapters.storage.google_drive.drive_storage_adapter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    adapter = GoogleDriveObjectStorageAdapter(
        settings=SimpleNamespace(google_drive_output_folder_id="drive-folder-id")
    )

    link = await adapter.store_bytes("jobs/geo-1/source/fragment-001.jpg", b"hello-image", "image/jpeg")

    assert link == "https://drive.google.com/file/d/file-123/view"
    assert _FakeAsyncClient.call["url"].startswith("https://www.googleapis.com/upload/drive/v3/files")
    assert _FakeAsyncClient.call["headers"]["Authorization"] == "Bearer access-token"
    body = _FakeAsyncClient.call["content"]
    assert b"hello-image" in body
    assert b"fragment-001.jpg" in body


@pytest.mark.asyncio
async def test_store_bytes_uses_dedicated_chunk_map_folder_when_path_prefix_matches(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.storage.google_drive.drive_storage_adapter.google.auth.default",
        lambda scopes: (_FakeCredentials(), "geoproperty-001"),
    )
    monkeypatch.setattr("src.adapters.storage.google_drive.drive_storage_adapter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    adapter = GoogleDriveObjectStorageAdapter(
        settings=SimpleNamespace(
            google_drive_output_folder_id="default-folder-id",
            google_drive_chunk_map_folder_id="chunk-map-folder-id",
        )
    )

    await adapter.store_bytes("region_chunk_maps/Carrara_chunks.png", b"png", "image/png")

    body = _FakeAsyncClient.call["content"]
    assert b"folder-region_chunk_maps" in body
    assert b"Carrara_chunks.png" in body

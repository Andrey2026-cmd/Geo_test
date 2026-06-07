import json
from types import SimpleNamespace

import httpx
import pytest

from src.adapters.storage.google_drive.drive_storage_adapter import GoogleDriveObjectStorageAdapter

class _FakeResponse:
    def __init__(self, payload: dict, *, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")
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

    async def post(
        self,
        url: str,
        content: bytes | None = None,
        headers: dict | None = None,
        json: dict | None = None,
        data: dict | None = None,
    ) -> _FakeResponse:
        self.__class__.calls.append(
            {"method": "POST", "url": url, "content": content, "headers": headers, "json": json, "data": data}
        )
        if "oauth2.googleapis.com/token" in url:
            return _FakeResponse({"access_token": "access-token"})
        if json is not None and json.get("mimeType") == "application/vnd.google-apps.folder":
            return _FakeResponse({"id": f"folder-{json['name']}"})
        self.__class__.call = {"url": url, "content": content, "headers": headers}
        return _FakeResponse({"id": "file-123", "webViewLink": "https://drive.google.com/file/d/file-123/view"})

    async def patch(self, url: str, content: bytes | None = None, headers: dict | None = None) -> _FakeResponse:
        self.__class__.calls.append({"method": "PATCH", "url": url, "content": content, "headers": headers})
        return _FakeResponse({"id": "file-123"})


class _ExistingFileAsyncClient(_FakeAsyncClient):
    async def get(self, url: str, params: dict, headers: dict) -> _FakeResponse:
        self.__class__.calls.append({"method": "GET", "url": url, "params": params, "headers": headers})
        if params.get("fields") == "id,webViewLink":
            return _FakeResponse({"id": "existing-file-1", "webViewLink": "https://drive.google.com/file/d/existing-file-1/view"})
        query = str(params.get("q") or "")
        if "fragment-001.jpg" in query:
            return _FakeResponse({"files": [{"id": "existing-file-1", "name": "fragment-001.jpg"}]})
        return _FakeResponse({"files": []})


class _ExistingSharedDriveFileAsyncClient(_FakeAsyncClient):
    async def get(self, url: str, params: dict, headers: dict) -> _FakeResponse:
        self.__class__.calls.append({"method": "GET", "url": url, "params": params, "headers": headers})
        if params.get("fields") == "id,webViewLink":
            if params.get("supportsAllDrives") is not True:
                return _FakeResponse({"error": {"message": "File not found"}}, status_code=404)
            return _FakeResponse({"id": "shared-file-1", "webViewLink": "https://drive.google.com/file/d/shared-file-1/view"})
        query = str(params.get("q") or "")
        if "fragment-001.jpg" in query:
            return _FakeResponse({"files": [{"id": "shared-file-1", "name": "fragment-001.jpg"}]})
        return _FakeResponse({"files": []})


class _RetrySuccessAsyncClient(_FakeAsyncClient):
    upload_attempts = 0

    async def post(
        self,
        url: str,
        content: bytes | None = None,
        headers: dict | None = None,
        json: dict | None = None,
        data: dict | None = None,
    ) -> _FakeResponse:
        self.__class__.calls.append(
            {"method": "POST", "url": url, "content": content, "headers": headers, "json": json, "data": data}
        )
        if "oauth2.googleapis.com/token" in url:
            return _FakeResponse({"access_token": "access-token"})
        if json is not None and json.get("mimeType") == "application/vnd.google-apps.folder":
            return _FakeResponse({"id": f"folder-{json['name']}"})
        self.__class__.upload_attempts += 1
        if self.__class__.upload_attempts == 1:
            raise httpx.ReadTimeout("upload timed out")
        self.__class__.call = {"url": url, "content": content, "headers": headers}
        return _FakeResponse({"id": "file-123", "webViewLink": "https://drive.google.com/file/d/file-123/view"})


class _AlwaysFailUploadAsyncClient(_FakeAsyncClient):
    async def post(
        self,
        url: str,
        content: bytes | None = None,
        headers: dict | None = None,
        json: dict | None = None,
        data: dict | None = None,
    ) -> _FakeResponse:
        self.__class__.calls.append(
            {"method": "POST", "url": url, "content": content, "headers": headers, "json": json, "data": data}
        )
        if "oauth2.googleapis.com/token" in url:
            return _FakeResponse({"access_token": "access-token"})
        if json is not None and json.get("mimeType") == "application/vnd.google-apps.folder":
            return _FakeResponse({"id": f"folder-{json['name']}"})
        raise httpx.ReadTimeout("upload timed out")


@pytest.mark.asyncio
async def test_store_bytes_uploads_multipart_drive_file(monkeypatch):
    monkeypatch.setattr("src.adapters.storage.google_drive.drive_storage_adapter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    adapter = GoogleDriveObjectStorageAdapter(
        settings=SimpleNamespace(
            google_drive_folder_id="drive-folder-id",
            google_oauth_client_id="client-id",
            google_oauth_client_secret="client-secret",
            google_oauth_refresh_token="refresh-token",
        )
    )

    link = await adapter.store_bytes("jobs/geo-1/source/fragment-001.jpg", b"hello-image", "image/jpeg")

    assert link == "https://drive.google.com/file/d/file-123/view"
    assert _FakeAsyncClient.call["url"].startswith("https://www.googleapis.com/upload/drive/v3/files")
    assert _FakeAsyncClient.call["headers"]["Authorization"] == "Bearer access-token"
    body = _FakeAsyncClient.call["content"]
    assert b"hello-image" in body
    assert b"fragment-001.jpg" in body
    token_calls = [call for call in _FakeAsyncClient.calls if call["method"] == "POST" and "oauth2.googleapis.com/token" in call["url"]]
    assert token_calls
    assert token_calls[0]["data"]["grant_type"] == "refresh_token"


@pytest.mark.asyncio
async def test_store_bytes_uses_dedicated_chunk_map_folder_when_path_prefix_matches(monkeypatch):
    monkeypatch.setattr("src.adapters.storage.google_drive.drive_storage_adapter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    adapter = GoogleDriveObjectStorageAdapter(
        settings=SimpleNamespace(
            google_drive_folder_id="default-folder-id",
            google_drive_chunk_map_folder_id="chunk-map-folder-id",
            google_oauth_client_id="client-id",
            google_oauth_client_secret="client-secret",
            google_oauth_refresh_token="refresh-token",
        )
    )

    await adapter.store_bytes("region_chunk_maps/Carrara_chunks.png", b"png", "image/png")

    body = _FakeAsyncClient.call["content"]
    assert b"folder-region_chunk_maps" in body
    assert b"Carrara_chunks.png" in body


@pytest.mark.asyncio
async def test_store_bytes_updates_existing_drive_file_for_same_path(monkeypatch):
    monkeypatch.setattr("src.adapters.storage.google_drive.drive_storage_adapter.httpx.AsyncClient", _ExistingFileAsyncClient)
    _ExistingFileAsyncClient.calls = []
    adapter = GoogleDriveObjectStorageAdapter(
        settings=SimpleNamespace(
            google_drive_folder_id="drive-folder-id",
            google_oauth_client_id="client-id",
            google_oauth_client_secret="client-secret",
            google_oauth_refresh_token="refresh-token",
        )
    )

    link = await adapter.store_bytes("jobs/geo-1/source/fragment-001.jpg", b"updated-image", "image/jpeg")

    assert link == "https://drive.google.com/file/d/existing-file-1/view"
    assert any(call["method"] == "PATCH" and "existing-file-1" in call["url"] for call in _ExistingFileAsyncClient.calls)
    assert not any(call["method"] == "POST" and "upload/drive/v3/files" in call["url"] for call in _ExistingFileAsyncClient.calls)


@pytest.mark.asyncio
async def test_store_bytes_updates_existing_shared_drive_file_with_supports_all_drives_metadata_lookup(monkeypatch):
    monkeypatch.setattr(
        "src.adapters.storage.google_drive.drive_storage_adapter.httpx.AsyncClient",
        _ExistingSharedDriveFileAsyncClient,
    )
    _ExistingSharedDriveFileAsyncClient.calls = []
    adapter = GoogleDriveObjectStorageAdapter(
        settings=SimpleNamespace(
            google_drive_folder_id="drive-folder-id",
            google_oauth_client_id="client-id",
            google_oauth_client_secret="client-secret",
            google_oauth_refresh_token="refresh-token",
        )
    )

    link = await adapter.store_bytes("jobs/geo-1/source/fragment-001.jpg", b"updated-image", "image/jpeg")

    assert link == "https://drive.google.com/file/d/shared-file-1/view"
    metadata_get_calls = [
        call
        for call in _ExistingSharedDriveFileAsyncClient.calls
        if call["method"] == "GET" and call["params"].get("fields") == "id,webViewLink"
    ]
    assert metadata_get_calls
    assert all(call["params"].get("supportsAllDrives") is True for call in metadata_get_calls)


@pytest.mark.asyncio
async def test_store_bytes_searches_drive_with_shared_drive_params(monkeypatch):
    monkeypatch.setattr("src.adapters.storage.google_drive.drive_storage_adapter.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    adapter = GoogleDriveObjectStorageAdapter(
        settings=SimpleNamespace(
            google_drive_folder_id="drive-folder-id",
            google_oauth_client_id="client-id",
            google_oauth_client_secret="client-secret",
            google_oauth_refresh_token="refresh-token",
        )
    )

    await adapter.store_bytes("Carrara/03_Stage1_Candidates/test.jpg", b"image", "image/jpeg")

    get_calls = [call for call in _FakeAsyncClient.calls if call["method"] == "GET"]
    assert get_calls
    assert all(call["params"].get("includeItemsFromAllDrives") is True for call in get_calls)
    assert all(call["params"].get("supportsAllDrives") is True for call in get_calls)
    assert all(call["params"].get("corpora") == "allDrives" for call in get_calls)


@pytest.mark.asyncio
async def test_store_bytes_requires_oauth_refresh_configuration(monkeypatch):
    monkeypatch.setattr("src.adapters.storage.google_drive.drive_storage_adapter.httpx.AsyncClient", _FakeAsyncClient)
    adapter = GoogleDriveObjectStorageAdapter(
        settings=SimpleNamespace(
            google_drive_folder_id="drive-folder-id",
            google_oauth_client_id="",
            google_oauth_client_secret="client-secret",
            google_oauth_refresh_token="refresh-token",
        )
    )

    with pytest.raises(ValueError, match="OAuth credentials are not fully configured"):
        await adapter.store_bytes("jobs/geo-1/source/fragment-001.jpg", b"hello-image", "image/jpeg")


@pytest.mark.asyncio
async def test_store_bytes_retries_transient_upload_timeout(monkeypatch):
    monkeypatch.setattr("src.adapters.storage.google_drive.drive_storage_adapter.httpx.AsyncClient", _RetrySuccessAsyncClient)
    _RetrySuccessAsyncClient.calls = []
    _RetrySuccessAsyncClient.upload_attempts = 0
    adapter = GoogleDriveObjectStorageAdapter(
        settings=SimpleNamespace(
            google_drive_folder_id="drive-folder-id",
            google_oauth_client_id="client-id",
            google_oauth_client_secret="client-secret",
            google_oauth_refresh_token="refresh-token",
        )
    )

    link = await adapter.store_bytes("jobs/geo-1/source/fragment-001.jpg", b"hello-image", "image/jpeg")

    assert link == "https://drive.google.com/file/d/file-123/view"
    assert _RetrySuccessAsyncClient.upload_attempts == 2


@pytest.mark.asyncio
async def test_store_bytes_raises_diagnostic_error_after_retries_exhausted(monkeypatch):
    monkeypatch.setattr("src.adapters.storage.google_drive.drive_storage_adapter.httpx.AsyncClient", _AlwaysFailUploadAsyncClient)
    _AlwaysFailUploadAsyncClient.calls = []
    adapter = GoogleDriveObjectStorageAdapter(
        settings=SimpleNamespace(
            google_drive_folder_id="drive-folder-id",
            google_oauth_client_id="client-id",
            google_oauth_client_secret="client-secret",
            google_oauth_refresh_token="refresh-token",
        )
    )

    with pytest.raises(RuntimeError, match="Google Drive upload failed after 3 attempts: ReadTimeout: upload timed out"):
        await adapter.store_bytes("jobs/geo-1/source/fragment-001.jpg", b"hello-image", "image/jpeg")

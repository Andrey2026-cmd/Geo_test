"""Google Drive object storage adapter."""
from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import Awaitable, Callable
from pathlib import PurePosixPath

import httpx

from src.domain.contracts.geo_ports import ObjectStoragePort

_DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&supportsAllDrives=true"
_FILES_URL = "https://www.googleapis.com/drive/v3/files?supportsAllDrives=true"
_FILE_URL = "https://www.googleapis.com/drive/v3/files/{file_id}"
_MEDIA_UPDATE_URL = "https://www.googleapis.com/upload/drive/v3/files/{file_id}?uploadType=media&supportsAllDrives=true"
_FOLDER_MIME_TYPE = "application/vnd.google-apps.folder"
_MAX_UPLOAD_ATTEMPTS = 3
_UPLOAD_RETRY_DELAY_S = 0.5


class GoogleDriveObjectStorageAdapter(ObjectStoragePort):
    """Store image artifacts in the configured Google Drive folder."""

    def __init__(self, *, settings, timeout_s: float = 60.0) -> None:
        self._settings = settings
        self._timeout_s = timeout_s

    async def store_bytes(self, path: str, content: bytes, content_type: str) -> str:
        """Upload bytes into Google Drive and return a stable view URL."""
        base_folder_id = self._resolve_folder_id(path)
        if not base_folder_id:
            raise ValueError("Google Drive output folder id is not configured")

        boundary = f"===============codex-{uuid.uuid4().hex}"
        file_name = self._build_file_name(path)

        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            token = await self._load_access_token(client=client)
            folder_id = await self._ensure_parent_folder(
                client=client,
                token=token,
                base_folder_id=base_folder_id,
                path=path,
            )
            existing_file_id = await self._find_existing_file(
                client=client,
                token=token,
                parent_id=folder_id,
                file_name=file_name,
            )
            if existing_file_id:
                payload = await self._retry_drive_write(
                    operation_name="update",
                    write_operation=lambda: self._update_existing_file(
                        client=client,
                        token=token,
                        existing_file_id=existing_file_id,
                        content=content,
                        content_type=content_type,
                    ),
                )
                return str(payload.get("webViewLink") or f"https://drive.google.com/file/d/{existing_file_id}/view")

            metadata = {"name": file_name, "parents": [folder_id]}
            body = self._build_multipart_body(
                boundary=boundary,
                metadata_json=json.dumps(metadata, separators=(",", ":")),
                content=content,
                content_type=content_type,
            )
            payload = await self._retry_drive_write(
                operation_name="upload",
                write_operation=lambda: self._create_new_file(
                    client=client,
                    token=token,
                    body=body,
                    boundary=boundary,
                ),
            )

        file_id = str(payload.get("id") or "").strip()
        if not file_id:
            raise ValueError("Google Drive upload response is missing file id")
        return str(payload.get("webViewLink") or f"https://drive.google.com/file/d/{file_id}/view")

    async def _retry_drive_write(
        self,
        *,
        operation_name: str,
        write_operation: Callable[[], Awaitable[dict]],
    ) -> dict:
        last_error: Exception | None = None
        for attempt in range(1, _MAX_UPLOAD_ATTEMPTS + 1):
            try:
                return await write_operation()
            except Exception as exc:
                last_error = exc
                if not self._is_retryable_drive_error(exc) or attempt >= _MAX_UPLOAD_ATTEMPTS:
                    raise RuntimeError(
                        f"Google Drive {operation_name} failed after {attempt} attempts: "
                        f"{self._describe_drive_exception(exc)}"
                    ) from exc
                await asyncio.sleep(_UPLOAD_RETRY_DELAY_S * attempt)
        raise RuntimeError(
            f"Google Drive {operation_name} failed after {_MAX_UPLOAD_ATTEMPTS} attempts: "
            f"{self._describe_drive_exception(last_error)}"
        )

    async def _update_existing_file(
        self,
        *,
        client: httpx.AsyncClient,
        token: str,
        existing_file_id: str,
        content: bytes,
        content_type: str,
    ) -> dict:
        response = await client.patch(
            _MEDIA_UPDATE_URL.format(file_id=existing_file_id),
            content=content,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": content_type,
            },
        )
        response.raise_for_status()
        metadata_response = await client.get(
            _FILE_URL.format(file_id=existing_file_id),
            params={
                "supportsAllDrives": True,
                "fields": "id,webViewLink",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        metadata_response.raise_for_status()
        return metadata_response.json()

    async def _create_new_file(
        self,
        *,
        client: httpx.AsyncClient,
        token: str,
        body: bytes,
        boundary: str,
    ) -> dict:
        response = await client.post(
            _UPLOAD_URL,
            content=body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": f'multipart/related; boundary="{boundary}"',
            },
        )
        response.raise_for_status()
        return response.json()

    async def _find_existing_file(
        self,
        *,
        client: httpx.AsyncClient,
        token: str,
        parent_id: str,
        file_name: str,
    ) -> str | None:
        """Return an existing file id for the target path so retries update instead of duplicate."""
        escaped_name = file_name.replace("\\", "\\\\").replace("'", "\\'")
        escaped_parent = parent_id.replace("\\", "\\\\").replace("'", "\\'")
        query = f"name = '{escaped_name}' and '{escaped_parent}' in parents and trashed = false"
        response = await client.get(
            _FILES_URL,
            params=self._shared_drive_list_params(
                q=query,
                fields="files(id,name,webViewLink)",
                pageSize=1,
            ),
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        files = list(response.json().get("files") or [])
        if not files:
            return None
        return str(files[0].get("id") or "").strip() or None

    @staticmethod
    def _build_file_name(path: str) -> str:
        normalized = str(path or "").strip().strip("/")
        if not normalized:
            raise ValueError("Drive storage path must not be empty")
        return PurePosixPath(normalized).name

    async def _ensure_parent_folder(
        self,
        *,
        client: httpx.AsyncClient,
        token: str,
        base_folder_id: str,
        path: str,
    ) -> str:
        """Create missing Google Drive folders from the storage path and return the final parent id."""
        parts = [part for part in PurePosixPath(str(path or "").strip().strip("/")).parts if part]
        folder_parts = list(parts[:-1])
        current_parent_id = base_folder_id
        for folder_name in folder_parts:
            current_parent_id = await self._get_or_create_folder(
                client=client,
                token=token,
                parent_id=current_parent_id,
                folder_name=folder_name,
            )
        return current_parent_id

    async def _get_or_create_folder(
        self,
        *,
        client: httpx.AsyncClient,
        token: str,
        parent_id: str,
        folder_name: str,
    ) -> str:
        escaped_name = folder_name.replace("\\", "\\\\").replace("'", "\\'")
        escaped_parent = parent_id.replace("\\", "\\\\").replace("'", "\\'")
        query = (
            f"name = '{escaped_name}' and "
            f"mimeType = '{_FOLDER_MIME_TYPE}' and "
            f"'{escaped_parent}' in parents and trashed = false"
        )
        search_response = await client.get(
            _FILES_URL,
            params=self._shared_drive_list_params(
                q=query,
                fields="files(id,name)",
                pageSize=1,
            ),
            headers={"Authorization": f"Bearer {token}"},
        )
        search_response.raise_for_status()
        files = list(search_response.json().get("files") or [])
        if files:
            return str(files[0]["id"])

        create_response = await client.post(
            _FILES_URL,
            json={"name": folder_name, "mimeType": _FOLDER_MIME_TYPE, "parents": [parent_id]},
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        create_response.raise_for_status()
        folder_id = str(create_response.json().get("id") or "").strip()
        if not folder_id:
            raise ValueError("Google Drive folder create response is missing folder id")
        return folder_id

    def _resolve_folder_id(self, path: str) -> str:
        normalized = str(path or "").strip().strip("/")
        if normalized.startswith("region_chunk_maps/"):
            dedicated = str(getattr(self._settings, "google_drive_chunk_map_folder_id", "") or "").strip()
            if dedicated:
                return dedicated
        return str(
            getattr(self._settings, "google_drive_folder_id", None)
            or getattr(self._settings, "google_drive_output_folder_id", None)
            or ""
        ).strip()

    @staticmethod
    def _shared_drive_list_params(**extra: object) -> dict[str, object]:
        """Return Drive list params that work for both My Drive and shared drives."""
        params: dict[str, object] = {
            "includeItemsFromAllDrives": True,
            "supportsAllDrives": True,
            "corpora": "allDrives",
        }
        params.update(extra)
        return params

    @staticmethod
    def _build_multipart_body(
        *,
        boundary: str,
        metadata_json: str,
        content: bytes,
        content_type: str,
    ) -> bytes:
        prefix = (
            f"--{boundary}\r\n"
            "Content-Type: application/json; charset=UTF-8\r\n\r\n"
            f"{metadata_json}\r\n"
            f"--{boundary}\r\n"
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode("utf-8")
        suffix = f"\r\n--{boundary}--".encode("utf-8")
        return prefix + content + suffix

    async def _load_access_token(self, *, client: httpx.AsyncClient) -> str:
        client_id = str(getattr(self._settings, "google_oauth_client_id", None) or "").strip()
        client_secret = str(getattr(self._settings, "google_oauth_client_secret", None) or "").strip()
        refresh_token = str(getattr(self._settings, "google_oauth_refresh_token", None) or "").strip()
        if not client_id or not client_secret or not refresh_token:
            raise ValueError("Google Drive OAuth credentials are not fully configured")
        response = await client.post(
            _TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()
        payload = response.json()
        token = str(payload.get("access_token") or "").strip()
        if not token:
            raise ValueError("Google Drive OAuth refresh did not return an access token")
        return token

    @staticmethod
    def _is_retryable_drive_error(exc: Exception) -> bool:
        if isinstance(exc, (httpx.TimeoutException, httpx.NetworkError)):
            return True
        if isinstance(exc, httpx.HTTPStatusError):
            return exc.response.status_code >= 500 or exc.response.status_code == 429
        return False

    @staticmethod
    def _describe_drive_exception(exc: Exception | None) -> str:
        if exc is None:
            return "unknown error"
        if isinstance(exc, httpx.HTTPStatusError):
            response = exc.response
            body = response.text.strip()
            body_suffix = f" body={body}" if body else ""
            return f"{type(exc).__name__}: status={response.status_code}{body_suffix}"
        message = str(exc).strip()
        if message:
            return f"{type(exc).__name__}: {message}"
        return type(exc).__name__

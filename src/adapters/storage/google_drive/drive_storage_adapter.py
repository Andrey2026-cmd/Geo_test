"""Google Drive object storage adapter."""
from __future__ import annotations

import json
import uuid
from pathlib import PurePosixPath

import google.auth
from google.auth.transport.requests import Request
import httpx

from src.domain.contracts.geo_ports import ObjectStoragePort

_DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.file"
_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&supportsAllDrives=true"
_FILES_URL = "https://www.googleapis.com/drive/v3/files?supportsAllDrives=true"
_FILE_URL = "https://www.googleapis.com/drive/v3/files/{file_id}"
_MEDIA_UPDATE_URL = "https://www.googleapis.com/upload/drive/v3/files/{file_id}?uploadType=media&supportsAllDrives=true"
_FOLDER_MIME_TYPE = "application/vnd.google-apps.folder"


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

        token = self._load_access_token()
        boundary = f"===============codex-{uuid.uuid4().hex}"
        file_name = self._build_file_name(path)

        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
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
                payload = metadata_response.json()
                return str(payload.get("webViewLink") or f"https://drive.google.com/file/d/{existing_file_id}/view")

            metadata = {"name": file_name, "parents": [folder_id]}
            body = self._build_multipart_body(
                boundary=boundary,
                metadata_json=json.dumps(metadata, separators=(",", ":")),
                content=content,
                content_type=content_type,
            )
            response = await client.post(
                _UPLOAD_URL,
                content=body,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": f'multipart/related; boundary="{boundary}"',
                },
            )
            response.raise_for_status()
            payload = response.json()

        file_id = str(payload.get("id") or "").strip()
        if not file_id:
            raise ValueError("Google Drive upload response is missing file id")
        return str(payload.get("webViewLink") or f"https://drive.google.com/file/d/{file_id}/view")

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
        return str(self._settings.google_drive_output_folder_id or "").strip()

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

    @staticmethod
    def _load_access_token() -> str:
        credentials, _project_id = google.auth.default(scopes=[_DRIVE_SCOPE])
        credentials.refresh(Request())
        token = str(credentials.token or "").strip()
        if not token:
            raise ValueError("Google Drive credentials refresh did not return an access token")
        return token

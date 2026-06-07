"""Migrate Google Sheets tabs and cell values between spreadsheets."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import google.auth
from google.auth.transport.requests import Request as GoogleAuthRequest
import httpx


_SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets"
_SHEETS_BASE_URL = "https://sheets.googleapis.com/v4/spreadsheets"
_OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"


@dataclass(frozen=True)
class OAuthRefreshCredentials:
    """OAuth refresh-token credentials for one Google user."""

    client_id: str
    client_secret: str
    refresh_token: str


@dataclass(frozen=True)
class SheetSnapshot:
    """In-memory copy of one sheet tab."""

    title: str
    values: list[list[str]]


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-spreadsheet-id", required=True)
    parser.add_argument("--destination-spreadsheet-id", required=True)
    parser.add_argument(
        "--source-impersonate-service-account",
        default="",
        help="Optional service account email used to read the source spreadsheet.",
    )
    parser.add_argument(
        "--destination-client-id",
        required=True,
        help="OAuth client id used to write into the destination spreadsheet.",
    )
    parser.add_argument(
        "--destination-client-secret",
        required=True,
        help="OAuth client secret used to write into the destination spreadsheet.",
    )
    parser.add_argument(
        "--destination-refresh-token",
        required=True,
        help="OAuth refresh token used to write into the destination spreadsheet.",
    )
    parser.add_argument(
        "--sheet",
        action="append",
        dest="sheet_titles",
        default=None,
        help="Optional exact sheet title to migrate. Repeat to limit the migration set.",
    )
    return parser.parse_args(argv)


async def main_async(args: argparse.Namespace) -> int:
    """Run the spreadsheet migration."""
    destination_credentials = OAuthRefreshCredentials(
        client_id=args.destination_client_id,
        client_secret=args.destination_client_secret,
        refresh_token=args.destination_refresh_token,
    )
    source_token = load_source_access_token(args.source_impersonate_service_account)
    destination_token = await exchange_refresh_token(destination_credentials)

    async with httpx.AsyncClient(timeout=60.0) as client:
        source_metadata = await get_spreadsheet_metadata(
            client=client,
            spreadsheet_id=args.source_spreadsheet_id,
            bearer_token=source_token,
        )
        destination_metadata = await get_spreadsheet_metadata(
            client=client,
            spreadsheet_id=args.destination_spreadsheet_id,
            bearer_token=destination_token,
        )
        source_titles = extract_sheet_titles(source_metadata)
        destination_titles = set(extract_sheet_titles(destination_metadata))
        selected_titles = select_titles(source_titles, args.sheet_titles)
        snapshots = [
            await get_sheet_snapshot(
                client=client,
                spreadsheet_id=args.source_spreadsheet_id,
                bearer_token=source_token,
                sheet_title=sheet_title,
            )
            for sheet_title in selected_titles
        ]

        for snapshot in snapshots:
            if snapshot.title not in destination_titles:
                await add_sheet(
                    client=client,
                    spreadsheet_id=args.destination_spreadsheet_id,
                    bearer_token=destination_token,
                    sheet_title=snapshot.title,
                )
                destination_titles.add(snapshot.title)
            await clear_sheet_values(
                client=client,
                spreadsheet_id=args.destination_spreadsheet_id,
                bearer_token=destination_token,
                sheet_title=snapshot.title,
            )
            if snapshot.values:
                await write_sheet_values(
                    client=client,
                    spreadsheet_id=args.destination_spreadsheet_id,
                    bearer_token=destination_token,
                    snapshot=snapshot,
                )

    print(
        json.dumps(
            {
                "status": "ok",
                "source_spreadsheet_id": args.source_spreadsheet_id,
                "destination_spreadsheet_id": args.destination_spreadsheet_id,
                "migrated_sheets": selected_titles,
            },
            ensure_ascii=True,
        )
    )
    return 0


def load_source_access_token(service_account_email: str) -> str:
    """Load the source Sheets access token from ambient or impersonated credentials."""
    service_account_email = str(service_account_email or "").strip()
    if service_account_email:
        return load_impersonated_access_token(service_account_email)
    return load_ambient_access_token()


def load_ambient_access_token() -> str:
    """Load a Sheets access token from ambient local credentials."""
    credentials, _project_id = google.auth.default(scopes=[_SHEETS_SCOPE])
    credentials.refresh(GoogleAuthRequest())
    token = str(credentials.token or "").strip()
    if not token:
        raise ValueError("Ambient Google credentials did not return an access token")
    return token


def load_impersonated_access_token(service_account_email: str) -> str:
    """Load a source access token by impersonating one service account through gcloud."""
    gcloud_executable = shutil.which("gcloud.cmd") or shutil.which("gcloud")
    if not gcloud_executable:
        raise ValueError("gcloud executable was not found on PATH")
    completed = subprocess.run(
        [
            gcloud_executable,
            "auth",
            "print-access-token",
            f"--impersonate-service-account={service_account_email}",
            f"--scopes={_SHEETS_SCOPE}",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    output_lines = [line.strip() for line in completed.stdout.splitlines() if line.strip()]
    if not output_lines:
        raise ValueError("gcloud impersonation did not return an access token")
    return output_lines[0]


async def exchange_refresh_token(credentials: OAuthRefreshCredentials) -> str:
    """Exchange one refresh token for a short-lived Sheets access token."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            _OAUTH_TOKEN_URL,
            data={
                "client_id": credentials.client_id,
                "client_secret": credentials.client_secret,
                "refresh_token": credentials.refresh_token,
                "grant_type": "refresh_token",
            },
        )
    response.raise_for_status()
    payload = response.json()
    token = str(payload.get("access_token") or "").strip()
    if not token:
        raise ValueError("OAuth refresh-token exchange did not return an access token")
    return token


async def get_spreadsheet_metadata(
    *,
    client: httpx.AsyncClient,
    spreadsheet_id: str,
    bearer_token: str,
) -> dict[str, Any]:
    """Fetch spreadsheet metadata including sheet titles."""
    response = await client.get(
        f"{_SHEETS_BASE_URL}/{spreadsheet_id}",
        params={"fields": "sheets.properties.title"},
        headers={"Authorization": f"Bearer {bearer_token}"},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("Unexpected spreadsheet metadata payload")
    return payload


def extract_sheet_titles(metadata: dict[str, Any]) -> list[str]:
    """Extract ordered sheet titles from spreadsheet metadata."""
    raw_sheets = metadata.get("sheets")
    if not isinstance(raw_sheets, list):
        return []
    titles: list[str] = []
    for raw_sheet in raw_sheets:
        if not isinstance(raw_sheet, dict):
            continue
        properties = raw_sheet.get("properties")
        if not isinstance(properties, dict):
            continue
        title = str(properties.get("title") or "").strip()
        if title:
            titles.append(title)
    return titles


def select_titles(source_titles: list[str], requested_titles: list[str] | None) -> list[str]:
    """Resolve the exact sheet titles that should be migrated."""
    if requested_titles is None:
        return source_titles
    missing = [title for title in requested_titles if title not in source_titles]
    if missing:
        raise ValueError(f"Requested source sheets are missing: {', '.join(missing)}")
    return requested_titles


async def get_sheet_snapshot(
    *,
    client: httpx.AsyncClient,
    spreadsheet_id: str,
    bearer_token: str,
    sheet_title: str,
) -> SheetSnapshot:
    """Read all used cells from one source sheet tab."""
    encoded_range = quote(sheet_title, safe="")
    response = await client.get(
        f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values/{encoded_range}",
        headers={"Authorization": f"Bearer {bearer_token}"},
    )
    response.raise_for_status()
    payload = response.json()
    raw_values = payload.get("values") if isinstance(payload, dict) else None
    if not isinstance(raw_values, list):
        return SheetSnapshot(title=sheet_title, values=[])
    values: list[list[str]] = []
    for raw_row in raw_values:
        if not isinstance(raw_row, list):
            continue
        values.append([str(cell) for cell in raw_row])
    return SheetSnapshot(title=sheet_title, values=values)


async def add_sheet(
    *,
    client: httpx.AsyncClient,
    spreadsheet_id: str,
    bearer_token: str,
    sheet_title: str,
) -> None:
    """Create one missing destination tab."""
    response = await client.post(
        f"{_SHEETS_BASE_URL}/{spreadsheet_id}:batchUpdate",
        headers={"Authorization": f"Bearer {bearer_token}"},
        json={"requests": [{"addSheet": {"properties": {"title": sheet_title}}}]},
    )
    response.raise_for_status()


async def clear_sheet_values(
    *,
    client: httpx.AsyncClient,
    spreadsheet_id: str,
    bearer_token: str,
    sheet_title: str,
) -> None:
    """Clear all existing destination values in one tab."""
    encoded_range = quote(sheet_title, safe="")
    response = await client.post(
        f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values/{encoded_range}:clear",
        headers={"Authorization": f"Bearer {bearer_token}"},
        json={},
    )
    response.raise_for_status()


async def write_sheet_values(
    *,
    client: httpx.AsyncClient,
    spreadsheet_id: str,
    bearer_token: str,
    snapshot: SheetSnapshot,
) -> None:
    """Write sheet values starting from A1."""
    encoded_range = quote(f"{snapshot.title}!A1", safe="")
    response = await client.put(
        f"{_SHEETS_BASE_URL}/{spreadsheet_id}/values/{encoded_range}",
        params={"valueInputOption": "RAW"},
        headers={"Authorization": f"Bearer {bearer_token}"},
        json={"range": f"{snapshot.title}!A1", "majorDimension": "ROWS", "values": snapshot.values},
    )
    response.raise_for_status()


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(sys.argv[1:] if argv is None else argv)
    return __import__("asyncio").run(main_async(args))


if __name__ == "__main__":
    raise SystemExit(main())

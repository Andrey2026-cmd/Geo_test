#!/usr/bin/env python3
"""Helper utility for Google Drive OAuth bootstrap with client-owned credentials."""
from __future__ import annotations

import argparse
import json
import secrets
import sys
import urllib.parse
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

DEFAULT_REDIRECT_URI = "urn:ietf:wg:oauth:2.0:oob"
DEFAULT_SCOPE = "https://www.googleapis.com/auth/drive"
TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"


def build_parser() -> argparse.ArgumentParser:
    """Return the CLI parser for Google Drive OAuth bootstrap tasks."""
    parser = argparse.ArgumentParser(
        description="Bootstrap Google Drive OAuth credentials for the GeoProperty Scout QLD project."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    auth_parser = subparsers.add_parser("print-auth-url", help="Print the Google OAuth consent URL.")
    auth_parser.add_argument("--client-id", required=True, help="Google OAuth client id.")
    auth_parser.add_argument(
        "--redirect-uri",
        default=DEFAULT_REDIRECT_URI,
        help=f"OAuth redirect URI. Default: {DEFAULT_REDIRECT_URI}",
    )
    auth_parser.add_argument(
        "--scope",
        default=DEFAULT_SCOPE,
        help=f"OAuth scope. Default: {DEFAULT_SCOPE}",
    )
    auth_parser.add_argument(
        "--state",
        default="",
        help="Optional explicit OAuth state. A random value is generated when omitted.",
    )

    exchange_parser = subparsers.add_parser("exchange-code", help="Exchange an OAuth code for tokens.")
    exchange_parser.add_argument("--client-id", required=True, help="Google OAuth client id.")
    exchange_parser.add_argument("--client-secret", required=True, help="Google OAuth client secret.")
    exchange_parser.add_argument("--code", required=True, help="Authorization code returned by Google.")
    exchange_parser.add_argument(
        "--redirect-uri",
        default=DEFAULT_REDIRECT_URI,
        help=f"OAuth redirect URI used during consent. Default: {DEFAULT_REDIRECT_URI}",
    )

    return parser


def print_auth_url(*, client_id: str, redirect_uri: str, scope: str, state: str) -> int:
    """Print the consent URL that the client must open in the browser."""
    effective_state = state or secrets.token_urlsafe(18)
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": scope,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": effective_state,
    }
    url = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"
    print(json.dumps({"auth_url": url, "state": effective_state}, ensure_ascii=False, indent=2))
    return 0


def exchange_code(*, client_id: str, client_secret: str, code: str, redirect_uri: str) -> int:
    """Exchange the Google authorization code for refresh/access tokens."""
    payload = {
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    }
    with httpx.Client(timeout=30.0) as client:
        response = client.post(
            TOKEN_URL,
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()
        tokens = response.json()

    refresh_token = str(tokens.get("refresh_token") or "").strip()
    if not refresh_token:
        raise RuntimeError(
            "Google token exchange succeeded but did not return refresh_token. "
            "Repeat consent with prompt=consent and access_type=offline."
        )

    result = {
        "refresh_token": refresh_token,
        "access_token": str(tokens.get("access_token") or "").strip(),
        "expires_in": tokens.get("expires_in"),
        "scope": str(tokens.get("scope") or "").strip(),
        "token_type": str(tokens.get("token_type") or "").strip(),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    """Run the selected bootstrap command."""
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "print-auth-url":
        return print_auth_url(
            client_id=args.client_id,
            redirect_uri=args.redirect_uri,
            scope=args.scope,
            state=args.state,
        )
    if args.command == "exchange-code":
        return exchange_code(
            client_id=args.client_id,
            client_secret=args.client_secret,
            code=args.code,
            redirect_uri=args.redirect_uri,
        )
    parser.error(f"Unsupported command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

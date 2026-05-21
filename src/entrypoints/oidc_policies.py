"""OIDC bearer verification policies for trusted Google entrypoints."""
from __future__ import annotations

import logging
from typing import Sequence

from fastapi import Request
from google.auth.transport import requests as grequests
from google.oauth2 import id_token


pubsub_logger = logging.getLogger("pubsub_push")
TRUSTED_GOOGLE_OIDC_ISSUERS = frozenset({"accounts.google.com", "https://accounts.google.com"})


def _read_bearer_token(request: Request, logger_name: str) -> str | None:
    """Return one bearer token from Authorization or log why it is absent."""
    auth_logger = logging.getLogger(logger_name)
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        auth_logger.error("Missing or invalid Authorization bearer header")
        return None

    token = auth[len("Bearer ") :].strip()
    if not token:
        auth_logger.error("Missing bearer token in Authorization header")
        return None
    return token


def _verify_google_oidc_claims(token: str, *, audience: str, logger_name: str) -> dict[str, object] | None:
    """Verify one Google OIDC token and return its claims when valid."""
    auth_logger = logging.getLogger(logger_name)
    try:
        claims = id_token.verify_oauth2_token(token, grequests.Request(), audience=audience)
    except Exception:
        auth_logger.error("Failed to verify internal OIDC token for audience %s", audience)
        return None

    issuer = str(claims.get("iss") or "").strip()
    if issuer not in TRUSTED_GOOGLE_OIDC_ISSUERS:
        auth_logger.error("Internal OIDC issuer mismatch; got=%s", issuer)
        return None

    if "email_verified" in claims and claims.get("email_verified") is not True:
        auth_logger.error("Internal OIDC email claim is not verified")
        return None

    return claims


def verify_pubsub_oidc_jwt(request: Request, settings) -> bool:
    """Authorize Pub/Sub push requests via Google-issued OIDC bearer token."""
    expected_audience = settings.pubsub_push_audience
    expected_email = settings.pubsub_push_service_account_email

    if not expected_audience or not expected_email:
        pubsub_logger.error(
            "Pub/Sub OIDC settings missing; audience=%s email=%s",
            expected_audience,
            expected_email,
        )
        return False

    token = _read_bearer_token(request, "pubsub_push")
    if token is None:
        return False

    claims = _verify_google_oidc_claims(token, audience=expected_audience, logger_name="pubsub_push")
    if claims is None:
        return False

    if claims.get("email") != expected_email:
        pubsub_logger.error("Pub/Sub OIDC email mismatch; expected=%s got=%s", expected_email, claims.get("email"))
        return False

    return True


def verify_internal_oidc_bearer(
    request: Request,
    *,
    expected_audience: str | None,
    allowed_service_accounts: Sequence[str],
    log_name: str,
) -> bool:
    """Authorize internal service-to-service requests via trusted Google OIDC."""
    auth_logger = logging.getLogger(log_name)
    normalized_allowed_accounts = {account.strip().lower() for account in allowed_service_accounts if account and account.strip()}
    if not expected_audience or not normalized_allowed_accounts:
        auth_logger.error(
            "Internal OIDC settings missing; audience=%s allowed_accounts_count=%s",
            expected_audience,
            len(normalized_allowed_accounts),
        )
        return False

    token = _read_bearer_token(request, log_name)
    if token is None:
        return False

    claims = _verify_google_oidc_claims(token, audience=expected_audience, logger_name=log_name)
    if claims is None:
        return False

    email = str(claims.get("email") or "").strip().lower()
    if not email or email not in normalized_allowed_accounts:
        auth_logger.error("Internal OIDC caller email mismatch; got=%s", claims.get("email"))
        return False

    return True

"""Compatibility facade for entrypoint authorization and idempotency policies."""
from __future__ import annotations

from src.entrypoints.idempotency_policies import normalize_idempotency_key_parts
from src.entrypoints.oidc_policies import (
    TRUSTED_GOOGLE_OIDC_ISSUERS,
    verify_internal_oidc_bearer,
    verify_pubsub_oidc_jwt,
)
from src.entrypoints.token_policies import has_valid_token, is_loopback_client, is_status_endpoint_request_authorized

__all__ = [
    "TRUSTED_GOOGLE_OIDC_ISSUERS",
    "has_valid_token",
    "is_loopback_client",
    "is_status_endpoint_request_authorized",
    "normalize_idempotency_key_parts",
    "verify_internal_oidc_bearer",
    "verify_pubsub_oidc_jwt",
]

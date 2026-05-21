"""Token and local-boundary policies for HTTP entrypoints."""
from __future__ import annotations

import hmac
import logging
from ipaddress import ip_address

from fastapi import Request


logger = logging.getLogger(__name__)


def has_valid_token(request: Request, expected_token: str | None, header_name: str) -> bool:
    """Verify one shared-secret header with constant-time comparison."""
    if not expected_token:
        logger.error("Expected auth token is not configured for header %s", header_name)
        return False

    provided_token = request.headers.get(header_name)
    if provided_token is None:
        logger.warning("Missing auth header %s", header_name)
        return False

    return hmac.compare_digest(provided_token, expected_token)


def is_loopback_client(request: Request) -> bool:
    """Return True when the request client is local to the runtime host."""
    client = request.client
    host = getattr(client, "host", None)
    if not host:
        return False

    normalized_host = str(host).strip().lower()
    if normalized_host == "localhost":
        return True

    try:
        return ip_address(normalized_host).is_loopback
    except ValueError:
        return False


def is_status_endpoint_request_authorized(request: Request, settings) -> bool:
    """Authorize health/status endpoints via loopback, public opt-in, or token."""
    if is_loopback_client(request):
        return True
    if settings.public_status_endpoints_enabled:
        return True
    return has_valid_token(request, settings.status_endpoint_token, "X-Status-Token")

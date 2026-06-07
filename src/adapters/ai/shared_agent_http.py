"""Shared backend HTTP transport for external bounded agent services."""
from __future__ import annotations

import asyncio
import uuid

import httpx
from google.auth.transport import requests as grequests
from google.oauth2 import id_token

from src.domain.agent_runtime import AgentCallMetadata, GeoAgentServiceRequest, GeoAgentServiceResponse


class ExternalAgentInvocationError(RuntimeError):
    """Raised when an external bounded agent service cannot be invoked safely."""


async def invoke_agent_service(
    *,
    service_url: str,
    audience: str | None,
    request_payload: dict[str, object],
    source_service: str,
    operation: str,
    timeout_seconds: int,
    max_retries: int,
    job_id: str | None = None,
    trace_id: str | None = None,
) -> dict[str, object]:
    """Post one versioned request to an external agent service and return the strict result payload."""
    normalized_url = str(service_url or "").strip()
    if not normalized_url:
        raise ValueError("External agent service url is not configured")

    correlation_id = uuid.uuid4().hex
    request_model = GeoAgentServiceRequest(
        contract_version="v1",
        correlation_id=correlation_id,
        payload=request_payload,
        metadata=AgentCallMetadata(
            source_service=source_service,
            operation=operation,
            job_id=job_id,
            trace_id=trace_id,
        ),
    )
    bearer_token = await _fetch_id_token(audience=str(audience or normalized_url).strip())
    attempts = max(1, int(max_retries) + 1)
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            async with httpx.AsyncClient(timeout=float(timeout_seconds)) as client:
                response = await client.post(
                    normalized_url,
                    json=request_model.model_dump(mode="json"),
                    headers={
                        "Authorization": f"Bearer {bearer_token}",
                        "Content-Type": "application/json",
                    },
                )
            response.raise_for_status()
            response_model = GeoAgentServiceResponse.model_validate(response.json())
            if response_model.error is not None:
                raise ExternalAgentInvocationError(response_model.error.message)
            return dict(response_model.result or {})
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt >= attempts:
                break
            await asyncio.sleep(0.5 * attempt)
    raise ExternalAgentInvocationError(str(last_error or "external_agent_invocation_failed"))


async def _fetch_id_token(*, audience: str) -> str:
    """Fetch one Google-signed ID token for internal Cloud Run service invocation."""
    token = await asyncio.to_thread(id_token.fetch_id_token, grequests.Request(), audience)
    normalized = str(token or "").strip()
    if not normalized:
        raise ExternalAgentInvocationError("external_agent_id_token_missing")
    return normalized

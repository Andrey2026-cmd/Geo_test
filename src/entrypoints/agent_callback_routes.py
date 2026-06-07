"""Internal callback routes for external bounded agent services."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from src.domain.agent_runtime import VisionAgentCallbackPayload

from .ingress_payload_support import IngressValidationError, parse_json_model, read_request_body_with_limit
from .oidc_policies import verify_internal_oidc_bearer

router = APIRouter()


def _allowed_vision_agent_callers(settings) -> list[str]:
    raw = str(getattr(settings, "geo_vision_agent_caller_service_accounts", "") or "")
    return [item.strip() for item in raw.split(",") if item.strip()]


@router.post("/agent-callback/vision")
async def vision_agent_callback(request: Request) -> JSONResponse:
    settings = request.app.state.settings
    if not verify_internal_oidc_bearer(
        request,
        expected_audience=getattr(settings, "geo_vision_callback_audience", None),
        allowed_service_accounts=_allowed_vision_agent_callers(settings),
        log_name="geo_vision_agent_callback",
    ):
        return JSONResponse(status_code=401, content={"error": "unauthorized"})

    try:
        body = await read_request_body_with_limit(request)
        payload = parse_json_model(body, VisionAgentCallbackPayload)
    except IngressValidationError:
        return JSONResponse(status_code=400, content={"error": "invalid_callback_payload"})

    return JSONResponse(
        status_code=202,
        content={
            "status": "accepted",
            "job_id": payload.job_id,
            "correlation_id": payload.correlation_id,
            "callback_status": payload.status,
        },
    )

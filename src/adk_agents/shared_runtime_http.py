"""Shared HTTP runtime surface for standalone bounded agent services."""
from __future__ import annotations

import inspect
import logging
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse

from src.domain.agent_runtime import AgentServiceError, GeoAgentServiceRequest, GeoAgentServiceResponse
from src.entrypoints.ingress_payload_support import IngressValidationError, parse_json_model, read_request_body_with_limit
from src.entrypoints.oidc_policies import verify_internal_oidc_bearer

logger = logging.getLogger(__name__)


async def run_agent_invocation(
    *,
    request_model: GeoAgentServiceRequest,
    settings,
    runner: Callable[[GeoAgentServiceRequest, object], dict[str, object] | Awaitable[dict[str, object]]],
) -> dict[str, object]:
    """Run one sync or async service-side agent runner."""
    result = runner(request_model, settings)
    if inspect.isawaitable(result):
        return await result
    return result


def create_agent_service_app(
    *,
    title: str,
    settings,
    runner: Callable[[GeoAgentServiceRequest, object], dict[str, object] | Awaitable[dict[str, object]]],
    log_name: str,
) -> FastAPI:
    """Build one deployable agent service app with auth and structured response envelopes."""
    app = FastAPI(title=title)
    app.state.settings = settings
    app.state.runner = runner
    router = APIRouter()

    @router.get("/health")
    async def health() -> JSONResponse:
        return JSONResponse(status_code=200, content={"status": "healthy"})

    @router.post("/invoke")
    async def invoke(request: Request) -> JSONResponse:
        runtime_settings = request.app.state.settings
        if not verify_internal_oidc_bearer(
            request,
            expected_audience=runtime_settings.agent_service_expected_audience,
            allowed_service_accounts=runtime_settings.allowed_service_accounts(),
            log_name=log_name,
        ):
            return JSONResponse(status_code=401, content={"error": "unauthorized"})

        try:
            body = await read_request_body_with_limit(request)
            request_model = parse_json_model(body, GeoAgentServiceRequest)
            result_payload = await run_agent_invocation(
                request_model=request_model,
                settings=runtime_settings,
                runner=request.app.state.runner,
            )
            response_model = GeoAgentServiceResponse(
                status="ok",
                contract_version=request_model.contract_version,
                correlation_id=request_model.correlation_id,
                result=result_payload,
            )
            return JSONResponse(status_code=200, content=response_model.model_dump(mode="json"))
        except IngressValidationError:
            return JSONResponse(status_code=400, content={"error": "invalid_request"})
        except Exception as exc:  # noqa: BLE001
            logger.exception("AGENT_SERVICE_INVOKE_FAILED", extra={"service": title, "log_name": log_name})
            response_model = GeoAgentServiceResponse(
                status="error",
                contract_version="v1",
                correlation_id="unknown",
                error=AgentServiceError(code="agent_runtime_error", message=str(exc), retriable=False),
            )
            return JSONResponse(status_code=500, content=response_model.model_dump(mode="json"))

    app.include_router(router)
    return app

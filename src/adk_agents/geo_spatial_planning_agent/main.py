"""Deployable HTTP entrypoint for the standalone geo spatial planning agent service."""
from __future__ import annotations

import base64

from src.adk_agents.geo_spatial_planning_agent.agent import root_agent
from src.adk_agents.geo_spatial_planning_agent.contracts import GeoSpatialPlanningAgentOutput
from src.adk_agents.shared_execution import build_json_content, run_root_agent
from src.adk_agents.shared_runtime_http import create_agent_service_app
from src.adk_agents.shared_settings import load_agent_service_settings
from src.domain.agent_runtime import GeoAgentServiceRequest


async def run_geo_spatial_planning_agent_service(request: GeoAgentServiceRequest, settings) -> dict[str, object]:
    """Execute the bounded spatial planning agent directly through ADK runtime."""
    payload = request.payload
    encoded_image = str(payload.get("image_bytes_base64") or "")
    return await run_root_agent(
        agent=root_agent,
        app_name="geo-spatial-planning-agent-service",
        user_id=request.metadata.job_id or request.correlation_id,
        payload_content=build_json_content(
            {
                "planning_mode": payload.get("planning_mode"),
                "scope_id": payload.get("scope_id"),
                "scope_name": payload.get("scope_name"),
                "parcel_catalog": payload.get("parcel_catalog") or [],
                "constraints": payload.get("constraints") or {},
                "validation_errors": payload.get("validation_errors") or [],
            },
            image_bytes=base64.b64decode(encoded_image.encode("utf-8")) if encoded_image else b"",
            image_mime_type=str(payload.get("image_mime_type") or "image/png"),
        ),
        output_schema=GeoSpatialPlanningAgentOutput,
    )


app = create_agent_service_app(
    title="Geo Spatial Planning Agent Service",
    settings=load_agent_service_settings(),
    runner=run_geo_spatial_planning_agent_service,
    log_name="geo_spatial_planning_agent_service",
)

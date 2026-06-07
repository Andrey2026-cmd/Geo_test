"""Deployable HTTP entrypoint for the standalone geo vision analysis agent service."""
from __future__ import annotations

import base64

from src.adk_agents.geo_vision_analysis_agent.agent import root_agent
from src.adk_agents.geo_vision_analysis_agent.contracts import GeoVisionAnalysisAgentOutput
from src.adk_agents.shared_execution import build_json_content, run_root_agent
from src.adk_agents.shared_runtime_http import create_agent_service_app
from src.adk_agents.shared_settings import load_agent_service_settings
from src.domain.agent_runtime import GeoAgentServiceRequest


async def run_geo_vision_analysis_agent_service(request: GeoAgentServiceRequest, settings) -> dict[str, object]:
    """Execute the bounded vision analysis agent directly through ADK runtime."""
    payload = request.payload
    encoded_image = str(payload.get("image_bytes_base64") or "")
    return await run_root_agent(
        agent=root_agent,
        app_name="geo-vision-analysis-agent-service",
        user_id=request.metadata.job_id or request.correlation_id,
        payload_content=build_json_content(
            {
                "analysis_stage": payload.get("analysis_stage") or "stage1_screening",
                "fragment_context": payload.get("fragment_context") or {},
                "timeout_s": payload.get("timeout_s") or 60,
            },
            image_bytes=base64.b64decode(encoded_image.encode("utf-8")) if encoded_image else b"",
            image_mime_type=str(payload.get("image_mime_type") or "image/jpeg"),
        ),
        output_schema=GeoVisionAnalysisAgentOutput,
    )


app = create_agent_service_app(
    title="Geo Vision Analysis Agent Service",
    settings=load_agent_service_settings(),
    runner=run_geo_vision_analysis_agent_service,
    log_name="geo_vision_analysis_agent_service",
)

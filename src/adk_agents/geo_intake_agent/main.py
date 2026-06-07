"""Deployable HTTP entrypoint for the standalone geo intake agent service."""
from __future__ import annotations

from src.adk_agents.geo_intake_agent.agent import root_agent
from src.adk_agents.geo_intake_agent.contracts import GeoIntakeAgentOutput
from src.adk_agents.shared_execution import build_json_content, run_root_agent
from src.adk_agents.shared_runtime_http import create_agent_service_app
from src.adk_agents.shared_settings import load_agent_service_settings
from src.domain.agent_runtime import GeoAgentServiceRequest


async def run_geo_intake_agent_service(request: GeoAgentServiceRequest, settings) -> dict[str, object]:
    """Execute the bounded intake agent directly through ADK runtime."""
    return await run_root_agent(
        agent=root_agent,
        app_name="geo-intake-agent-service",
        user_id=request.metadata.job_id or request.correlation_id,
        payload_content=build_json_content({"raw_text": str(request.payload.get("raw_text") or "").strip()}),
        output_schema=GeoIntakeAgentOutput,
    )


app = create_agent_service_app(
    title="Geo Intake Agent Service",
    settings=load_agent_service_settings(),
    runner=run_geo_intake_agent_service,
    log_name="geo_intake_agent_service",
)

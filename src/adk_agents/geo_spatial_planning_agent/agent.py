"""Geo spatial planning ADK agent assembly."""

import os
from typing import Any

from google.adk.agents import llm_agent
from google.adk.sessions import vertex_ai_session_service
from vertexai.preview.reasoning_engines import AdkApp

from .contracts import GeoSpatialPlanningAgentOutput
from .prompt_config import GEO_SPATIAL_PLANNING_DESCRIPTION, GEO_SPATIAL_PLANNING_INSTRUCTION


VertexAiSessionService = vertex_ai_session_service.VertexAiSessionService

_AGENT_NAME = os.getenv("GEO_SPATIAL_PLANNING_AGENT_NAME", "Geo_Spatial_Planning_Agent")
_AGENT_MODEL = os.getenv("GEO_SPATIAL_PLANNING_AGENT_MODEL", "gemini-2.5-flash")
_AGENT_DESCRIPTION = os.getenv(
    "GEO_SPATIAL_PLANNING_AGENT_DESCRIPTION",
    GEO_SPATIAL_PLANNING_DESCRIPTION,
)


def session_service_builder() -> VertexAiSessionService:
    """Create the ADK session service for the geo spatial planning runtime."""
    return VertexAiSessionService()


_root_llm_agent = llm_agent.LlmAgent(
    name=_AGENT_NAME,
    model=_AGENT_MODEL,
    description=_AGENT_DESCRIPTION,
    sub_agents=[],
    instruction=GEO_SPATIAL_PLANNING_INSTRUCTION,
    output_schema=GeoSpatialPlanningAgentOutput,
    tools=[],
)

root_agent = _root_llm_agent
_runtime_app = AdkApp(agent=root_agent, session_service_builder=session_service_builder)


async def stream_query(query: str, user_id: str = "test") -> Any:
    """Streaming query helper for local/runtime debugging."""
    async for chunk in _runtime_app.async_stream_query(message=query, user_id=user_id):
        yield chunk

"""Deployment and runtime configuration for the geo vision analysis ADK agent."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GeoVisionAnalysisAgentDeployConfig:
    """Immutable deployment configuration for the geo vision analysis ADK runtime."""

    name: str = "geo_vision_analysis_agent"
    model: str = "gemini-2.5-flash"
    description: str = "Geo vision analysis runtime agent."

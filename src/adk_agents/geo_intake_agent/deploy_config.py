"""Deployment and runtime configuration for the geo intake ADK agent."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GeoIntakeAgentDeployConfig:
    """Immutable deployment configuration for the geo intake ADK runtime."""

    name: str = "geo_intake_agent"
    model: str = "gemini-2.5-flash"
    description: str = "Geo intake runtime agent."

"""Deployment and runtime configuration for the geo spatial planning ADK agent."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GeoSpatialPlanningAgentDeployConfig:
    """Immutable deployment configuration for the geo spatial planning ADK runtime."""

    name: str = "geo_spatial_planning_agent"
    model: str = "gemini-2.5-flash"
    description: str = "Geo spatial planning runtime agent."

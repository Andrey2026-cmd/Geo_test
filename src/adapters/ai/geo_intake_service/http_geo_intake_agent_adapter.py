"""HTTP adapter for the external geo intake agent service."""
from __future__ import annotations

from src.adk_agents.geo_intake_agent.contracts import GeoIntakeAgentOutput
from src.domain.contracts.geo_ports import GeoIntakeAgentPort
from src.domain.geo import GeoIntakeInterpretation

from ..shared_agent_http import invoke_agent_service


class HttpGeoIntakeAgentAdapter(GeoIntakeAgentPort):
    """Invoke the external geo intake agent service and map its output into domain models."""

    def __init__(self, *, settings) -> None:
        self._settings = settings

    async def interpret(self, raw_text: str) -> GeoIntakeInterpretation:
        payload = await invoke_agent_service(
            service_url=str(getattr(self._settings, "geo_intake_agent_service_url", "") or "").strip(),
            audience=getattr(self._settings, "geo_intake_agent_audience", None),
            request_payload={"raw_text": raw_text},
            source_service="geoproperty-backend",
            operation="geo_intake",
            timeout_seconds=int(getattr(self._settings, "geo_agent_request_timeout_seconds", 60) or 60),
            max_retries=int(getattr(self._settings, "geo_agent_max_retries", 1) or 1),
        )
        validated = GeoIntakeAgentOutput.model_validate(payload)
        return GeoIntakeInterpretation.model_validate(validated.model_dump())

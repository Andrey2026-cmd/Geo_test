"""Vertex provider placeholder.

GeoProperty uses `gemini_structured` for the active structured Gemini runtime.
This class is kept only as a safe provider-registry boundary until a dedicated
Vertex adapter is implemented.
"""
from __future__ import annotations

import time

from .vertex_errors import build_error_result


class VertexProvider:
    provider_name = "vertex"

    def __init__(self, *, settings=None, timeout_s: float = 120.0, agent_resource_override: str | None = None) -> None:
        self.settings = settings
        self.timeout_s = timeout_s
        self.agent_resource_override = agent_resource_override

    def generate(self, request):
        return build_error_result(
            started=time.perf_counter(),
            retry_count=0,
            model=getattr(request, "model", "") or "vertex",
            provider_name=self.provider_name,
            error_type="provider_not_configured",
            message="Use LLM_PROVIDER=gemini_structured for GeoProperty structured runtime.",
            retriable=False,
        )

from __future__ import annotations

from dataclasses import dataclass

from .llm_base_contracts import TaskName

_GEO_STRUCTURED_TASKS: frozenset[TaskName] = frozenset(
    {"geo_intake_task", "geo_spatial_planning_task", "geo_vision_analysis_task"}
)


@dataclass(frozen=True)
class ProviderRoutingDecision:
    path_name: str
    structured_provider_used: bool


def select_provider_path(task: TaskName) -> ProviderRoutingDecision:
    if task in _GEO_STRUCTURED_TASKS:
        return ProviderRoutingDecision(path_name="geo_structured_runtime", structured_provider_used=True)
    return ProviderRoutingDecision(path_name="default", structured_provider_used=False)

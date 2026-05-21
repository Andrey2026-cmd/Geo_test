from __future__ import annotations

from typing import Final

GEO_INTAKE_OUTPUT_KIND: Final[str] = "geo_intake_output"
GEO_SPATIAL_PLANNING_OUTPUT_KIND: Final[str] = "geo_spatial_planning_output"
GEO_VISION_OUTPUT_KIND: Final[str] = "geo_vision_output"

_ALIASES: dict[str, str] = {
    "geo_intake_task": GEO_INTAKE_OUTPUT_KIND,
    "geo_spatial_planning_task": GEO_SPATIAL_PLANNING_OUTPUT_KIND,
    "geo_vision_analysis_task": GEO_VISION_OUTPUT_KIND,
}


def canonicalize_contract_kind(value: object) -> str:
    normalized = str(value or "").strip().lower()
    return _ALIASES.get(normalized, normalized)

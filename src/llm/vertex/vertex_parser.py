"""Generic Vertex/Gemini response parsing helpers for Geo-AI tasks."""
from __future__ import annotations

import json
from typing import Any


def extract_text_from_vertex_response(response: Any) -> str:
    """Best-effort text extraction from common Vertex/Gemini response shapes."""
    if isinstance(response, str):
        return response
    text = getattr(response, "text", None)
    if isinstance(text, str):
        return text
    if isinstance(response, dict):
        if isinstance(response.get("text"), str):
            return str(response["text"])
        if isinstance(response.get("output"), str):
            return str(response["output"])
    return str(response)


def parse_json_response(response: Any) -> dict[str, Any]:
    """Parse a provider response into a JSON object."""
    text = extract_text_from_vertex_response(response).strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("vertex_response_json_object_required")
    return parsed


def selector_mode_name(contract_kind: str | None = None) -> str:
    """Return the parser mode name for diagnostics."""
    normalized = (contract_kind or "geo_intake_task").strip().lower()
    if normalized == "geo_spatial_planning_task":
        return "geo_spatial_planning_contract_boundary_v1"
    if normalized == "geo_vision_analysis_task":
        return "geo_vision_contract_boundary_v1"
    return "geo_intake_contract_boundary_v1"

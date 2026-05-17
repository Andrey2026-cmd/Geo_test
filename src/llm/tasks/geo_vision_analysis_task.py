"""LLM task contract for Geo-AI parcel-aware vision analysis."""
from __future__ import annotations

from typing import Any

from src.llm.core.result import LLMResult
from src.llm.tasks.helpers.task_request_builder import ProviderRequestParts
import json

from src.llm.transport.json_extract import extract_first_json_object


def build_provider_request(payload: dict[str, Any], _meta: Any) -> ProviderRequestParts:
    """Build the provider request for parcel-aware image analysis."""
    instructions = (
        "Analyze the provided Queensland aerial/satellite map fragment. "
        "Return strict JSON with keys: fragment_id, analysis_status, parcels. "
        "Each parcel item must include parcel_id, findings, parcel_summary, analysis_confidence."
    )
    return ProviderRequestParts(
        instructions=instructions,
        input=f"{instructions}\n\nFragment context:\n{payload.get('fragment_context') or {}}",
        model=str(payload.get("model") or ""),
    )


def parse_provider_response(result: LLMResult) -> dict[str, Any]:
    """Parse structured Geo vision output."""
    if result.error is not None:
        raise ValueError(result.error.message_redacted)
    payload = json.loads(extract_first_json_object(result.text or ""))
    if not isinstance(payload.get("parcels"), list):
        raise ValueError("geo_vision_parcels_required")
    return payload

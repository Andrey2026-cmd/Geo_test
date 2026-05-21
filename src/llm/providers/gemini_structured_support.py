"""Support helpers for the Gemini structured provider."""
from __future__ import annotations

import importlib
import importlib.util
import json
from typing import Any

from ..core.request import LLMRequest, MediaInput

_VERTEXAI_SPEC = importlib.util.find_spec("vertexai")
vertexai = importlib.import_module("vertexai") if _VERTEXAI_SPEC is not None else None
generative_models = importlib.import_module("vertexai.generative_models") if _VERTEXAI_SPEC is not None else None


def build_user_content(request: LLMRequest) -> Any:
    """Build text-only or multimodal request content for Gemini."""
    if not request.media_inputs:
        return request.input

    part_cls = getattr(generative_models, "Part", None) if generative_models else None
    if part_cls is None or not hasattr(part_cls, "from_data"):
        raise RuntimeError("vertexai Part.from_data is not available for multimodal input")

    parts: list[Any] = [part_cls.from_text(request.input)]
    for media_input in request.media_inputs:
        parts.append(build_media_part(part_cls, media_input))
    return parts


def build_media_part(part_cls: Any, media_input: MediaInput) -> Any:
    """Build one media part for Gemini multimodal input."""
    return part_cls.from_data(data=media_input.data, mime_type=media_input.mime_type)


def build_generation_config(*, response_schema: dict[str, Any], response_mime_type: str, temperature: float | None) -> Any:
    """Build provider generation config or a plain dict fallback."""
    payload: dict[str, Any] = {
        "response_mime_type": response_mime_type,
        "response_schema": response_schema,
    }
    if temperature is not None:
        payload["temperature"] = temperature

    generation_config_cls = getattr(generative_models, "GenerationConfig", None) if generative_models else None
    if callable(generation_config_cls):
        return generation_config_cls(**payload)
    return payload


def get_model_client(*, cached_client: Any, project: str | None, location: str, model: str) -> Any:
    """Return a cached Gemini GenerativeModel client, creating it if needed."""
    if cached_client is not None:
        return cached_client

    if vertexai is None or generative_models is None:
        raise RuntimeError("vertexai SDK with generative models is not installed")

    if not project:
        raise ValueError("VERTEX_PROJECT is not configured")

    init_fn = getattr(vertexai, "init", None)
    if callable(init_fn):
        init_fn(project=project, location=location)

    model_cls = getattr(generative_models, "GenerativeModel", None)
    if not callable(model_cls):
        raise RuntimeError("vertexai.generative_models.GenerativeModel is not available")

    return model_cls(model)


def extract_payload(response: Any, *, contract_kind: str) -> dict[str, Any]:
    """Extract the matching structured payload from a Gemini response."""
    matcher = build_candidate_matcher(contract_kind)

    candidate = find_payload_candidate(response, matcher=matcher)
    if isinstance(candidate, dict):
        return candidate

    response_text = getattr(response, "text", None)
    if isinstance(response_text, str) and response_text.strip():
        parsed = json.loads(response_text)
        candidate = find_payload_candidate(parsed, matcher=matcher)
        if isinstance(candidate, dict):
            return candidate

    dumped = to_dict(response)
    candidate = find_payload_candidate(dumped, matcher=matcher)
    if isinstance(candidate, dict):
        return candidate

    raise ValueError(
        "invalid_output: Gemini structured provider response is missing JSON payload "
        f"matching contract '{contract_kind}'"
    )


def find_payload_candidate(value: Any, *, matcher: Any) -> dict[str, Any] | None:
    """Recursively search for the first payload candidate that matches the contract."""
    if isinstance(value, dict):
        if matcher(value):
            return value
        for child in value.values():
            nested = find_payload_candidate(child, matcher=matcher)
            if nested is not None:
                return nested
        return None

    if isinstance(value, list):
        for item in value:
            nested = find_payload_candidate(item, matcher=matcher)
            if nested is not None:
                return nested
        return None

    if hasattr(value, "to_dict"):
        return find_payload_candidate(value.to_dict(), matcher=matcher)

    if hasattr(value, "model_dump"):
        return find_payload_candidate(value.model_dump(), matcher=matcher)

    return None


def build_candidate_matcher(contract_kind: str):
    """Return a contract-aware matcher for extracting the right JSON object."""
    normalized = (contract_kind or "").strip()
    if normalized == "geo_intake_task":
        return is_geo_intake_payload
    if normalized == "geo_spatial_planning_task":
        return is_geo_spatial_planning_payload
    if normalized == "geo_vision_analysis_task":
        return is_geo_vision_payload
    return lambda payload: isinstance(payload, dict)


def is_geo_intake_payload(payload: dict[str, Any]) -> bool:
    """Return True when payload matches the intake agent contract shape."""
    return "intent" in payload and "region_candidates" in payload


def is_geo_vision_payload(payload: dict[str, Any]) -> bool:
    """Return True when payload matches the vision agent contract shape."""
    return "fragment_id" in payload and "parcels" in payload


def is_geo_spatial_planning_payload(payload: dict[str, Any]) -> bool:
    """Return True when payload matches the spatial planning agent contract shape."""
    mode = payload.get("planning_mode")
    return mode in {"region_chunk_planning", "chunk_puzzle_planning"}


def to_dict(value: Any) -> dict[str, Any] | None:
    """Convert provider objects into dicts when possible."""
    if isinstance(value, dict):
        return value
    if hasattr(value, "to_dict"):
        dumped = value.to_dict()
        if isinstance(dumped, dict):
            return dumped
    if hasattr(value, "model_dump"):
        dumped = value.model_dump()
        if isinstance(dumped, dict):
            return dumped
    return None

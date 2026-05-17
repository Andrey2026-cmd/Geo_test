"""LLM task contract for Geo-AI text intake."""
from __future__ import annotations

from typing import Any

from src.llm.core.result import LLMResult
from src.llm.tasks.helpers.task_request_builder import ProviderRequestParts
import json

from src.llm.transport.json_extract import extract_first_json_object


def build_provider_request(payload: dict[str, Any], _meta: Any) -> ProviderRequestParts:
    """Build the provider request for structured region-intake interpretation."""
    raw_text = str(payload.get("raw_text") or "").strip()
    instructions = (
        "Interpret the user Telegram text as a Queensland property screening command. "
        "Return strict JSON with keys: intent, raw_text, region_candidates, needs_clarification, confirmation_text."
    )
    return ProviderRequestParts(
        instructions=instructions,
        input=f"{instructions}\n\nUser text:\n{raw_text}",
        model=str(payload.get("model") or ""),
    )


def parse_provider_response(result: LLMResult) -> dict[str, Any]:
    """Parse structured Geo intake output."""
    if result.error is not None:
        raise ValueError(result.error.message_redacted)
    payload = json.loads(extract_first_json_object(result.text or ""))
    if not isinstance(payload.get("region_candidates"), list):
        raise ValueError("geo_intake_region_candidates_required")
    return payload

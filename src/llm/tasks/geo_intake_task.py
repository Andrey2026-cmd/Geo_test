"""LLM task contract for Geo-AI text intake."""
from __future__ import annotations

from typing import Any

from src.adk_agents.geo_intake_agent.contracts import GeoIntakeAgentOutput
from src.adk_agents.geo_intake_agent.prompt_config import GEO_INTAKE_INSTRUCTION
from src.llm.core.result import LLMResult
from src.llm.tasks.helpers.task_request_builder import ProviderRequestParts
import json

from src.llm.transport.json_extract import extract_first_json_object

_STATE_NORMALIZATION = {
    "queensland": "QLD",
    "qld": "QLD",
    "new south wales": "NSW",
    "nsw": "NSW",
    "victoria": "VIC",
    "vic": "VIC",
    "south australia": "SA",
    "sa": "SA",
    "western australia": "WA",
    "wa": "WA",
    "tasmania": "TAS",
    "tas": "TAS",
    "northern territory": "NT",
    "nt": "NT",
    "australian capital territory": "ACT",
    "act": "ACT",
}


def _normalize_state(value: object) -> str:
    """Normalize provider state names to compact backend contract values."""
    normalized = str(value or "").strip()
    if not normalized:
        return "QLD"
    canonical = _STATE_NORMALIZATION.get(normalized.lower())
    if canonical:
        return canonical
    if len(normalized) <= 8:
        return normalized.upper()
    return "QLD"


def _normalize_region_candidates(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize provider-produced region candidates before strict validation."""
    raw_candidates = payload.get("region_candidates")
    if not isinstance(raw_candidates, list):
        return payload

    normalized_candidates: list[Any] = []
    for candidate in raw_candidates:
        if not isinstance(candidate, dict):
            normalized_candidates.append(candidate)
            continue
        normalized_candidate = dict(candidate)
        normalized_candidate["state"] = _normalize_state(candidate.get("state"))
        normalized_candidates.append(normalized_candidate)

    normalized_payload = dict(payload)
    normalized_payload["region_candidates"] = normalized_candidates
    return normalized_payload


def build_provider_request(payload: dict[str, Any], _meta: Any) -> ProviderRequestParts:
    """Build the provider request for structured region-intake interpretation."""
    raw_text = str(payload.get("raw_text") or "").strip()
    contract_block = (
        "Technical output contract for backend transport: "
        "Return strict JSON with keys: intent, raw_text, region_candidates, chunk_ids, needs_clarification, confirmation_text. "
        "Allowed intents: show_chunk_map, run_chunks, show_status, show_result, help, start, out_of_scope. "
        "Each region_candidates item must include display_name, official_name, state, confidence, source."
    )
    instructions = f"{GEO_INTAKE_INSTRUCTION}\n\n{contract_block}"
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
    payload = _normalize_region_candidates(payload)
    validated = GeoIntakeAgentOutput.model_validate(payload)
    return validated.model_dump()

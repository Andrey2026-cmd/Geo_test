"""LLM task contract for Geo-AI spatial planning."""
from __future__ import annotations

from typing import Any

import json

from src.adk_agents.geo_spatial_planning_agent.contracts import (
    ChunkPuzzlePlanningOutput,
    RegionChunkPlanningOutput,
)
from src.adk_agents.geo_spatial_planning_agent.prompt_config import (
    GEO_SPATIAL_CHUNK_PUZZLE_INSTRUCTION,
    GEO_SPATIAL_PLANNING_INSTRUCTION,
    GEO_SPATIAL_REGION_CHUNK_INSTRUCTION,
)
from src.llm.core.request import MediaInput
from src.llm.core.result import LLMResult
from src.llm.tasks.helpers.task_request_builder import ProviderRequestParts
from src.llm.transport.json_extract import extract_first_json_object

_SUPPORTED_PLANNING_MODES = {"region_chunk_planning", "chunk_puzzle_planning"}


def _normalize_planning_mode(payload: dict[str, Any]) -> str:
    mode = str(payload.get("planning_mode") or "").strip()
    if mode not in _SUPPORTED_PLANNING_MODES:
        raise ValueError(f"Unsupported planning_mode: {mode}")
    return mode


def build_provider_request(payload: dict[str, Any], _meta: Any) -> ProviderRequestParts:
    """Build the provider request for structured Geo spatial planning."""
    planning_mode = _normalize_planning_mode(payload)
    stage_instruction = (
        GEO_SPATIAL_REGION_CHUNK_INSTRUCTION
        if planning_mode == "region_chunk_planning"
        else GEO_SPATIAL_CHUNK_PUZZLE_INSTRUCTION
    )
    contract_block = (
        "Technical output contract for backend transport: "
        "Return strict JSON with keys: planning_mode, chunks, unassigned_parcel_ids, warnings."
        if planning_mode == "region_chunk_planning"
        else "Technical output contract for backend transport: "
        "Return strict JSON with keys: planning_mode, fragments, unassigned_parcel_ids, warnings."
    )
    instructions = f"{GEO_SPATIAL_PLANNING_INSTRUCTION}\n\n{stage_instruction}\n\n{contract_block}"
    planning_context = {
        "planning_mode": planning_mode,
        "scope_id": str(payload.get("scope_id") or ""),
        "scope_name": str(payload.get("scope_name") or ""),
        "constraints": payload.get("constraints") or {},
        "validation_errors": payload.get("validation_errors") or [],
        "parcel_catalog": payload.get("parcel_catalog") or [],
    }
    return ProviderRequestParts(
        instructions=instructions,
        input=f"{instructions}\n\nPlanning context:\n{planning_context}",
        context={"planning_mode": planning_mode},
        timeout_s=int(payload.get("timeout_s") or 0) or None,
        media_inputs=[
            MediaInput(
                mime_type=str(payload.get("image_mime_type") or "image/png"),
                data=bytes(payload.get("image_bytes") or b""),
            )
        ],
        model=str(payload.get("model") or ""),
    )


def parse_provider_response(result: LLMResult) -> dict[str, Any]:
    """Parse structured Geo spatial planning output."""
    if result.error is not None:
        raise ValueError(result.error.message_redacted)
    payload = json.loads(extract_first_json_object(result.text or ""))
    mode = str(payload.get("planning_mode") or "").strip()
    if mode == "region_chunk_planning":
        validated = RegionChunkPlanningOutput.model_validate(payload)
        return validated.model_dump()
    if mode == "chunk_puzzle_planning":
        validated = ChunkPuzzlePlanningOutput.model_validate(payload)
        return validated.model_dump()
    raise ValueError(f"Unsupported planning_mode: {mode}")

"""LLM task contract for Geo-AI parcel-aware vision analysis."""
from __future__ import annotations

from typing import Any

from src.adk_agents.geo_vision_analysis_agent.contracts import GeoVisionAnalysisAgentOutput
from src.adk_agents.geo_vision_analysis_agent.prompt_config import (
    GEO_VISION_ANALYSIS_INSTRUCTION,
    GEO_VISION_STAGE1_INSTRUCTION,
    GEO_VISION_STAGE2_INSTRUCTION,
)
from src.llm.core.result import LLMResult
from src.llm.core.request import MediaInput
from src.llm.tasks.helpers.task_request_builder import ProviderRequestParts
import json

from src.llm.transport.json_extract import extract_first_json_object

_SUPPORTED_ANALYSIS_STAGES = {"stage1_screening", "stage2_detailed_review"}


def _normalize_analysis_stage(payload: dict[str, Any]) -> str:
    stage = str(payload.get("analysis_stage") or payload.get("review_stage") or "stage1_screening").strip()
    if stage not in _SUPPORTED_ANALYSIS_STAGES:
        raise ValueError(f"Unsupported analysis_stage: {stage}")
    return stage


def _stage_instruction(analysis_stage: str) -> str:
    if analysis_stage == "stage2_detailed_review":
        return GEO_VISION_STAGE2_INSTRUCTION
    return GEO_VISION_STAGE1_INSTRUCTION


def _stage_contract_block(analysis_stage: str) -> str:
    if analysis_stage == "stage2_detailed_review":
        return (
            "Technical output contract for backend transport: "
            "Analyze the provided Queensland aerial/satellite map fragment in detailed review mode. "
            "You may only analyze parcel_ids listed under analysis_parcel_ids. "
            "Do not return findings for deferred_parcel_ids or parcels outside the allowed set. "
            "Use only feature_key values from the provided feature_catalog. "
            "Return strict JSON with keys: fragment_id, analysis_status, parcels. "
            "Each parcel item must include parcel_id, findings, parcel_summary, analysis_confidence. "
            "Each finding must include feature_key, confidence, evidence_description, image_zone, is_ambiguous, ambiguity_reason."
        )
    return (
        "Technical output contract for backend transport: "
        "Analyze the provided Queensland aerial/satellite map fragment in lightweight screening mode. "
        "You may only analyze parcel_ids listed under analysis_parcel_ids. "
        "Do not return findings for deferred_parcel_ids or parcels outside the allowed set. "
        "Use only feature_key values from the provided feature_catalog. "
        "Return strict JSON with keys: fragment_id, analysis_status, parcels. "
        "Each parcel item must include parcel_id, findings, parcel_summary, analysis_confidence. "
        "Each finding should stay concise and focus on candidate-screening signals."
    )


def build_provider_request(payload: dict[str, Any], _meta: Any) -> ProviderRequestParts:
    """Build the provider request for parcel-aware image analysis."""
    fragment_context = payload.get("fragment_context") or {}
    feature_catalog = fragment_context.get("feature_catalog") or []
    analysis_stage = _normalize_analysis_stage(payload)
    contract_block = _stage_contract_block(analysis_stage)
    stage_instruction = _stage_instruction(analysis_stage)
    instructions = f"{GEO_VISION_ANALYSIS_INSTRUCTION}\n\n{stage_instruction}\n\n{contract_block}"
    filtered_features = [
        feature
        for feature in feature_catalog
        if isinstance(feature, dict)
        and bool(feature.get("enabled", False))
        and bool(feature.get("stage1_enabled" if analysis_stage == "stage1_screening" else "stage2_enabled", False))
    ]
    sanitized_fragment_context = dict(fragment_context)
    sanitized_fragment_context["feature_catalog"] = filtered_features
    return ProviderRequestParts(
        instructions=instructions,
        input=(
            f"{instructions}\n\n"
            f"Analysis stage:\n{analysis_stage}\n\n"
            f"Fragment context:\n{sanitized_fragment_context}\n\n"
            f"Feature catalog:\n{filtered_features}"
        ),
        context={"analysis_stage": analysis_stage},
        timeout_s=int(payload.get("timeout_s") or 0) or None,
        media_inputs=[
            MediaInput(
                mime_type=str(payload.get("image_mime_type") or "image/jpeg"),
                data=bytes(payload.get("image_bytes") or b""),
            )
        ],
        model=str(payload.get("model") or ""),
    )


def parse_provider_response(result: LLMResult) -> dict[str, Any]:
    """Parse structured Geo vision output."""
    if result.error is not None:
        raise ValueError(result.error.message_redacted)
    payload = json.loads(extract_first_json_object(result.text or ""))
    validated = GeoVisionAnalysisAgentOutput.model_validate(payload)
    return validated.model_dump()

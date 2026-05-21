from __future__ import annotations

from typing import Any


def _string_schema() -> dict[str, Any]:
    return {"type": "STRING"}


def _number_schema() -> dict[str, Any]:
    return {"type": "NUMBER"}


def _boolean_schema() -> dict[str, Any]:
    return {"type": "BOOLEAN"}


def build_geo_intake_response_schema() -> dict[str, Any]:
    return {
        "type": "OBJECT",
        "required": ["intent", "raw_text", "region_candidates", "needs_clarification", "confirmation_text"],
        "additionalProperties": False,
        "properties": {
            "intent": _string_schema(),
            "raw_text": _string_schema(),
            "region_candidates": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "required": ["display_name", "official_name", "confidence", "source"],
                    "additionalProperties": False,
                    "properties": {
                        "display_name": _string_schema(),
                        "official_name": _string_schema(),
                        "state": _string_schema(),
                        "confidence": _number_schema(),
                        "source": _string_schema(),
                    },
                },
            },
            "needs_clarification": _boolean_schema(),
            "confirmation_text": _string_schema(),
        },
    }


def build_geo_vision_response_schema() -> dict[str, Any]:
    return {
        "type": "OBJECT",
        "required": ["fragment_id", "analysis_status", "parcels"],
        "additionalProperties": False,
        "properties": {
            "fragment_id": _string_schema(),
            "analysis_status": _string_schema(),
            "parcels": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "required": ["parcel_id", "findings", "parcel_summary", "analysis_confidence"],
                    "additionalProperties": False,
                    "properties": {
                        "parcel_id": _string_schema(),
                        "findings": {
                            "type": "ARRAY",
                            "items": {
                                "type": "OBJECT",
                                "required": [
                                    "feature_key",
                                    "confidence",
                                    "evidence_description",
                                    "image_zone",
                                ],
                                "additionalProperties": False,
                                "properties": {
                                    "feature_key": _string_schema(),
                                    "confidence": _number_schema(),
                                    "evidence_description": _string_schema(),
                                    "image_zone": {
                                        "type": "OBJECT",
                                        "required": ["x", "y", "width", "height"],
                                        "additionalProperties": False,
                                        "properties": {
                                            "x": _number_schema(),
                                            "y": _number_schema(),
                                            "width": _number_schema(),
                                            "height": _number_schema(),
                                        },
                                    },
                                    "is_ambiguous": _boolean_schema(),
                                    "ambiguity_reason": _string_schema(),
                                },
                            },
                        },
                        "parcel_summary": _string_schema(),
                        "analysis_confidence": _number_schema(),
                    },
                },
            },
        },
    }


def build_geo_spatial_planning_response_schema() -> dict[str, Any]:
    assignment_schema = {
        "type": "OBJECT",
        "required": ["assigned_parcel_ids", "reason"],
        "additionalProperties": False,
        "properties": {
            "chunk_id": _string_schema(),
            "fragment_id": _string_schema(),
            "assigned_parcel_ids": {"type": "ARRAY", "items": _string_schema()},
            "reason": _string_schema(),
        },
    }
    return {
        "type": "OBJECT",
        "required": ["planning_mode"],
        "additionalProperties": False,
        "properties": {
            "planning_mode": _string_schema(),
            "chunks": {"type": "ARRAY", "items": assignment_schema},
            "fragments": {"type": "ARRAY", "items": assignment_schema},
            "unassigned_parcel_ids": {"type": "ARRAY", "items": _string_schema()},
            "warnings": {"type": "ARRAY", "items": _string_schema()},
        },
    }


def build_vertex_response_schema(task_name: str | None = None) -> dict[str, Any]:
    normalized = (task_name or "geo_intake_task").strip().lower()
    if normalized == "geo_spatial_planning_task":
        return build_geo_spatial_planning_response_schema()
    if normalized == "geo_vision_analysis_task":
        return build_geo_vision_response_schema()
    return build_geo_intake_response_schema()


def build_vertex_structured_contract(task_name: str | None = None) -> tuple[dict[str, Any], str]:
    normalized = (task_name or "geo_intake_task").strip().lower()
    return build_vertex_response_schema(normalized), normalized

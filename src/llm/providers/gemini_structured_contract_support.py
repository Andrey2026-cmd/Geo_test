from __future__ import annotations

from typing import Any

from src.llm.core.request import LLMRequest
from src.llm.vertex.vertex_schema_builder import build_vertex_response_schema
from src.llm.vertex.vertex_schema_validator import validate_against_schema


def resolve_contract_kind(request: LLMRequest, structured_output: dict[str, Any] | None) -> str:
    """Resolve the contract kind used for payload extraction and logging."""
    name = structured_output.get("name") if isinstance(structured_output, dict) else None
    if isinstance(name, str) and name.strip():
        return name.strip()
    return request.task


def resolve_response_schema(request: LLMRequest) -> tuple[dict[str, Any], str]:
    """Resolve the provider response schema and contract kind for one request."""
    structured_output = request.structured_output if isinstance(request.structured_output, dict) else None
    schema = structured_output.get("schema") if structured_output else None
    contract_kind = resolve_contract_kind(request, structured_output)

    if isinstance(schema, dict):
        return schema, contract_kind
    return build_vertex_response_schema(request.task), contract_kind


def validate_payload_for_task(*, request: LLMRequest, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate one extracted payload against the task's runtime response schema."""
    ok, reason = validate_against_schema(payload, build_vertex_response_schema(request.task))
    if not ok:
        raise ValueError(f"invalid_output: {reason}")
    return payload

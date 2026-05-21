"""Shared ingress payload validation helpers."""
from __future__ import annotations

import json

from fastapi import Request
from pydantic import BaseModel, ValidationError

MAX_INGRESS_BODY_BYTES = 256 * 1024


class IngressValidationError(ValueError):
    """Raised when ingress payload is malformed or violates schema."""


class IngressBodyTooLargeError(ValueError):
    """Raised when request body exceeds boundary size limits."""


async def read_request_body_with_limit(request: Request, *, max_bytes: int = MAX_INGRESS_BODY_BYTES) -> bytes:
    """Read the request body and enforce the ingress byte ceiling."""
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            parsed_content_length = int(content_length)
        except ValueError as exc:
            raise IngressValidationError("invalid_content_length") from exc
        if parsed_content_length > max_bytes:
            raise IngressBodyTooLargeError("request_body_too_large")

    body = await request.body()
    if len(body) > max_bytes:
        raise IngressBodyTooLargeError("request_body_too_large")
    return body


def parse_json_model(body: bytes, model: type[BaseModel]) -> BaseModel:
    """Parse one Pydantic model from raw JSON bytes using ingress-safe errors."""
    try:
        return model.model_validate_json(body)
    except ValidationError as exc:
        raise IngressValidationError("invalid_payload_schema") from exc
    except json.JSONDecodeError as exc:
        raise IngressValidationError("invalid_json") from exc

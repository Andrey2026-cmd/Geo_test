from __future__ import annotations

from typing import Any

from pydantic import BaseModel


def build_soft_prompt(prompt: str, schema_model: type[BaseModel]) -> str:
    """Build the soft-fallback prompt that requests plain JSON output."""
    fields: list[str] = []
    for name, field in schema_model.model_fields.items():
        fields.append(f"- {name}: {field.annotation}")
    return (
        "Return ONLY valid JSON.\n"
        "No markdown.\n"
        "All fields must be present.\n"
        "Use empty string for unknown values.\n"
        "missing must be an array of strings.\n"
        "confidence must be a number between 0 and 1.\n"
        "Schema:\n"
        + "\n".join(fields)
        + "\n\n"
        + prompt
    )


def sanitize_payload(value: Any, *, parent_key: str | None) -> Any:
    """Sanitize validated payload values into backend-safe transport output."""
    if isinstance(value, str):
        trimmed = value.strip()
        if not trimmed:
            return None
        return trimmed[:2000]
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            cleaned = sanitize_payload(item, parent_key=str(key))
            if cleaned is None:
                continue
            if isinstance(cleaned, dict) and not cleaned:
                continue
            out[str(key)] = cleaned
        return out
    if isinstance(value, list):
        items = [sanitize_payload(item, parent_key=parent_key) for item in value]
        return [item for item in items if item is not None]
    return value


def truncate_raw(value: str | None) -> str | None:
    """Limit raw model output stored in extraction results."""
    if not value:
        return value
    return value[:20000]

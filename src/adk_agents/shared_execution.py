"""Direct ADK execution helpers for standalone bounded agent services."""
from __future__ import annotations

import json
import uuid
from collections.abc import Iterable
from typing import Any

from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types


def build_json_content(
    payload: dict[str, object],
    *,
    image_bytes: bytes | None = None,
    image_mime_type: str | None = None,
) -> types.Content:
    """Build one user content object for bounded ADK execution."""
    parts: list[types.Part] = [
        types.Part.from_text(text=json.dumps(payload, ensure_ascii=True, separators=(",", ":")))
    ]
    if image_bytes:
        parts.append(types.Part.from_bytes(data=image_bytes, mime_type=image_mime_type or "image/jpeg"))
    return types.Content(role="user", parts=parts)


async def run_root_agent(
    *,
    agent,
    app_name: str,
    user_id: str,
    payload_content: types.Content,
    output_schema,
) -> dict[str, Any]:
    """Execute one ADK root agent directly and return strict structured output."""
    runner = Runner(
        app_name=app_name,
        agent=agent,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )
    session_id = uuid.uuid4().hex
    merged_text = ""
    try:
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=payload_content,
        ):
            merged_text = _merge_text_parts(getattr(getattr(event, "content", None), "parts", None))
    finally:
        await runner.close()
    if not merged_text.strip():
        raise ValueError("adk_agent_empty_response")
    validated = output_schema.model_validate_json(merged_text)
    return dict(validated.model_dump(mode="json"))


def _merge_text_parts(parts: Iterable[object] | None) -> str:
    """Merge non-thought text parts into one structured JSON body."""
    if parts is None:
        return ""
    text_parts: list[str] = []
    for part in parts:
        text_value = getattr(part, "text", None)
        if text_value and not bool(getattr(part, "thought", False)):
            text_parts.append(str(text_value))
    return "\n".join(text_parts)

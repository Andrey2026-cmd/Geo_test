"""Command parsing for the first Geo-AI control flow."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CommandKind = Literal["start", "help", "new_task", "status", "result", "unsupported"]

_HELP_ALIASES = {"/help", "help"}
_START_ALIASES = {"/start", "start"}
_STATUS_ALIASES = {"/status", "status"}
_RESULT_ALIASES = {"/result", "result"}
_NEW_TASK_ALIASES = {"/new_task", "new_task"}


class ParsedTelegramCommand(BaseModel):
    """Structured command routing result for backend use."""

    model_config = ConfigDict(extra="forbid")

    kind: CommandKind
    raw_text: str = Field(min_length=1)
    region_query: str | None = None


def parse_telegram_command(raw_text: str) -> ParsedTelegramCommand:
    """Parse Telegram text into a backend-owned command shape."""
    normalized = str(raw_text or "").strip()
    lowered = normalized.lower()

    if not normalized:
        return ParsedTelegramCommand(kind="unsupported", raw_text=" ", region_query=None)
    if lowered in _START_ALIASES:
        return ParsedTelegramCommand(kind="start", raw_text=normalized)
    if lowered in _HELP_ALIASES:
        return ParsedTelegramCommand(kind="help", raw_text=normalized)
    if lowered in _STATUS_ALIASES:
        return ParsedTelegramCommand(kind="status", raw_text=normalized)
    if lowered in _RESULT_ALIASES:
        return ParsedTelegramCommand(kind="result", raw_text=normalized)

    for alias in _NEW_TASK_ALIASES:
        if lowered == alias:
            return ParsedTelegramCommand(kind="new_task", raw_text=normalized)
        prefix = f"{alias} "
        if lowered.startswith(prefix):
            region_query = normalized[len(prefix) :].strip()
            return ParsedTelegramCommand(kind="new_task", raw_text=normalized, region_query=region_query or None)

    if normalized.startswith("/"):
        return ParsedTelegramCommand(kind="unsupported", raw_text=normalized)

    return ParsedTelegramCommand(kind="new_task", raw_text=normalized, region_query=normalized)

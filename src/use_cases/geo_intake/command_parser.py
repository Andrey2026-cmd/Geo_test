"""Command parsing for the first Geo-AI control flow."""
from __future__ import annotations

import re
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
    chunk_ids: list[int] = Field(default_factory=list)
    selection_mode: str | None = None
    selected_fragment_index: int | None = Field(default=None, ge=1)
    selected_parcel_query: str | None = None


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
            parsed_region, chunk_ids = _extract_region_and_chunks(region_query)
            return ParsedTelegramCommand(
                kind="new_task",
                raw_text=normalized,
                region_query=parsed_region or None,
                chunk_ids=chunk_ids,
                selection_mode=_extract_selection_mode(region_query),
                selected_fragment_index=_extract_fragment_index(region_query),
                selected_parcel_query=_extract_parcel_query(region_query),
            )

    if normalized.startswith("/"):
        return ParsedTelegramCommand(kind="unsupported", raw_text=normalized)

    parsed_region, chunk_ids = _extract_region_and_chunks(normalized)
    return ParsedTelegramCommand(
        kind="new_task",
        raw_text=normalized,
        region_query=parsed_region,
        chunk_ids=chunk_ids,
        selection_mode=_extract_selection_mode(normalized),
        selected_fragment_index=_extract_fragment_index(normalized),
        selected_parcel_query=_extract_parcel_query(normalized),
    )


def _extract_region_and_chunks(text: str) -> tuple[str, list[int]]:
    normalized = " ".join(str(text or "").strip().split())
    if not normalized:
        return "", []

    matches = list(re.finditer(r"\bchunks?\b|\u0447\u0430\u043d\u043a(?:\u0438|\u0430|\u043e\u0432)?\b", normalized, flags=re.IGNORECASE))
    if not matches:
        return normalized, []

    first_match = matches[0]
    region = normalized[: first_match.start()].strip(" ,")
    tail = normalized[first_match.end() :].strip(" ,")
    tail = re.split(r"\b(?:whole\s*chunk|full\s*chunk|ai\s*fragment|fragment|parcel|address|lot\s*plan|lot/plan|lot_plan|lotplan|cadastre)\b", tail, maxsplit=1, flags=re.IGNORECASE)[0].strip(" ,")
    chunk_ids = [int(value) for value in re.findall(r"\d+", tail) if int(value) > 0]
    return region or normalized, chunk_ids

def _extract_selection_mode(text: str) -> str | None:
    normalized = " ".join(str(text or "").strip().split()).lower()
    if not normalized:
        return None
    if re.search(r"\b(whole\s*chunk|full\s*chunk|весь\s*чанк|полный\s*чанк)\b", normalized):
        return "whole_chunk"
    if re.search(r"\b(ai\s*fragment|fragment|фрагмент(?:ы|а)?|puzzle)\b", normalized):
        return "ai_fragment"
    if re.search(r"\b(parcel|address|lot\s*plan|lot/plan|lot_plan|lotplan|участок|адрес|лот\s*план|cadastre|кадастр)\b", normalized):
        return "cadastral_parcel"
    return None


def _extract_fragment_index(text: str) -> int | None:
    normalized = " ".join(str(text or "").strip().split()).lower()
    if not re.search(r"\b(?:fragment|ai\s*fragment|puzzle)\b", normalized):
        return None
    tail = re.split(r"\b(?:ai\s*fragment|fragment|puzzle)\b", normalized, maxsplit=1)[-1]
    matches = [int(value) for value in re.findall(r"\b\d+\b", tail) if int(value) > 0]
    return matches[0] if matches else None

def _extract_parcel_query(text: str) -> str | None:
    normalized = " ".join(str(text or "").strip().split())
    lowered = normalized.lower()
    for keyword in ("parcel", "address", "lot plan", "lot/plan", "lot_plan", "lotplan", "участок", "адрес", "лот план", "cadastre", "кадастр"):
        index = lowered.find(keyword)
        if index >= 0:
            tail = normalized[index + len(keyword) :].strip(" ,:-")
            return tail or None
    return None

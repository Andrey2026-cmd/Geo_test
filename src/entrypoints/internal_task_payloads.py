"""Legacy internal-task DTOs kept only for fail-closed compatibility."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from src.entrypoints.telegram_payloads import MAX_IDENTIFIER_LENGTH


class MemorySummaryTaskRequest(BaseModel):
    """Deprecated assistant-era task request kept only for import compatibility."""

    model_config = ConfigDict(extra="forbid")

    lead_id: str | None = Field(default=None, min_length=1, max_length=MAX_IDENTIFIER_LENGTH)

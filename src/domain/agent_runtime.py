"""Transport contracts for backend-to-agent service invocation."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class AgentCallMetadata(BaseModel):
    """Correlation metadata attached to one backend-to-agent call."""

    model_config = ConfigDict(extra="forbid")

    source_service: str = Field(min_length=1)
    operation: str = Field(min_length=1)
    job_id: str | None = Field(default=None, min_length=1)
    trace_id: str | None = Field(default=None, min_length=1)


class GeoAgentServiceRequest(BaseModel):
    """Versioned backend request envelope for one agent service invocation."""

    model_config = ConfigDict(extra="forbid")

    contract_version: str = Field(min_length=1)
    correlation_id: str = Field(min_length=1)
    payload: dict[str, object]
    metadata: AgentCallMetadata


class AgentServiceError(BaseModel):
    """Structured agent service failure details returned to backend adapters."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    retriable: bool = False


class GeoAgentServiceResponse(BaseModel):
    """Versioned agent service response envelope returned to backend adapters."""

    model_config = ConfigDict(extra="forbid")

    status: str = Field(min_length=1)
    contract_version: str = Field(min_length=1)
    correlation_id: str = Field(min_length=1)
    result: dict[str, object] | None = None
    error: AgentServiceError | None = None


class VisionAgentCallbackPayload(BaseModel):
    """Backend-consumable async callback payload from the external vision agent service."""

    model_config = ConfigDict(extra="forbid")

    contract_version: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    correlation_id: str = Field(min_length=1)
    status: str = Field(min_length=1)
    result: dict[str, object] | None = None
    error: AgentServiceError | None = None

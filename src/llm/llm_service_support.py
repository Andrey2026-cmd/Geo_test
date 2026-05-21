from __future__ import annotations

from dataclasses import dataclass

from ..settings import load_settings
from .core.result import LLMResult as CoreLLMResult
from .llm_base_contracts import LLMResult, TaskName
from .provider_routing import ProviderRoutingDecision, select_provider_path
from .providers.base import LLMProvider
from .providers.gemini_structured_provider import GeminiStructuredProvider
from .providers.registry import get_provider


@dataclass(frozen=True)
class LLMServiceRuntimeConfig:
    settings: object
    mode: str
    model: str
    provider: LLMProvider | None


def build_runtime_config(
    *,
    settings=None,
    mode: str | None = None,
    model: str | None = None,
    provider: LLMProvider | None = None,
) -> LLMServiceRuntimeConfig:
    """Resolve shared LLM runtime configuration from explicit args and settings."""
    resolved_settings = settings or load_settings()
    return LLMServiceRuntimeConfig(
        settings=resolved_settings,
        mode=(mode or resolved_settings.llm_gateway_mode or "stub").strip().lower(),
        model=model or resolved_settings.llm_model,
        provider=provider or get_provider(resolved_settings),
    )


def build_stub_result(task: TaskName) -> LLMResult:
    """Return a controlled non-live result for disabled runtime modes."""
    return LLMResult(task=task, ok=False, error={"kind": "NON_LIVE", "message": "non_live_mode"})


def build_routing_error_result(*, task: TaskName, reason: str) -> LLMResult:
    """Return a controlled task result when provider routing fails before execution."""
    return LLMResult(
        task=task,
        ok=False,
        error={"kind": "ROUTING_ERROR", "message": f"structured_provider_unavailable: {reason}"},
    )


def build_provider_error_result(task: TaskName, provider_result: CoreLLMResult, fallback_message: str) -> LLMResult:
    """Normalize provider/runtime failures into the backend LLM result contract."""
    kind = provider_result.error.type if provider_result.error else "UNKNOWN"
    message = provider_result.error.message_redacted if provider_result.error else fallback_message
    return LLMResult(task=task, ok=False, error={"kind": kind, "message": message})


def resolve_task_provider(
    *,
    task: TaskName,
    default_provider: LLMProvider,
    structured_runtime_provider: LLMProvider | None,
    settings,
) -> tuple[LLMProvider, ProviderRoutingDecision, LLMProvider | None]:
    """Resolve the provider and routing path for one backend-owned task execution."""
    routing = select_provider_path(task)
    if not routing.structured_provider_used:
        return default_provider, routing, structured_runtime_provider

    if structured_runtime_provider is None:
        structured_runtime_provider = GeminiStructuredProvider(settings=settings)
    return structured_runtime_provider, routing, structured_runtime_provider

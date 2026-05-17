from __future__ import annotations

import logging
import time
from typing import Any

from ..settings import load_settings
from .core.result import LLMResult as CoreLLMResult
from .llm_base_contracts import LLMMeta, LLMResult, TaskName
from .llm_task_registry import get_task_implementation, validate_task_registry
from .provider_routing import ProviderRoutingDecision, select_provider_path
from .providers.base import LLMProvider
from .providers.gemini_structured_provider import GeminiStructuredProvider
from .providers.registry import get_provider
from .tasks.helpers.task_request_builder import ProviderRequestParts, provider_parts_to_core_request

logger = logging.getLogger(__name__)


class LLMService:
    """Backend-owned LLM task runner for Geo-AI structured tasks."""

    def __init__(
        self,
        provider: LLMProvider | None = None,
        *,
        mode: str | None = None,
        model: str | None = None,
        settings=None,
    ) -> None:
        self.settings = settings or load_settings()
        self.mode = (mode or self.settings.llm_gateway_mode or "stub").strip().lower()
        self.model = model or self.settings.llm_model
        self.provider = provider or get_provider(self.settings)
        self._structured_runtime_provider: LLMProvider | None = None
        validate_task_registry()

    async def run(self, task: TaskName, payload: dict[str, Any], meta: LLMMeta | None = None) -> LLMResult:
        """Run one registered LLM task and validate the task-level response."""
        llm_meta = meta or LLMMeta()
        if self.mode != "live":
            return self._stub_result(task)

        started = time.perf_counter()
        task_module = get_task_implementation(task)
        prepared_payload = dict(payload)
        prepared_payload.setdefault("model", self.model)

        try:
            selected_provider, routing = self._select_provider_for_task(task)
        except Exception as exc:  # noqa: BLE001
            logger.exception("LLM_PROVIDER_SELECTION_FAILED", extra={"task": task, "trace_id": llm_meta.trace_id})
            return self._controlled_routing_error(task=task, reason=str(exc))

        provider_parts: ProviderRequestParts = task_module.build_provider_request(prepared_payload, llm_meta)
        provider_name = getattr(selected_provider, "provider_name", "unknown")
        logger.info(
            "LLM_REQUEST_STARTED",
            extra={
                "task": task,
                "provider": provider_name,
                "trace_id": llm_meta.trace_id,
                "job_id": llm_meta.job_id,
                "execution_path": routing.path_name,
            },
        )

        core_request = provider_parts_to_core_request(provider_parts, task=task, meta=llm_meta, max_retries=1)
        provider_result: CoreLLMResult = selected_provider.generate(core_request)

        try:
            data = task_module.parse_provider_response(provider_result)
            latency_ms = int((time.perf_counter() - started) * 1000)
            logger.info(
                "LLM_RESPONSE_RECEIVED",
                extra={
                    "task": task,
                    "provider": provider_name,
                    "latency_ms": latency_ms,
                    "status": "ok",
                    "trace_id": llm_meta.trace_id,
                    "job_id": llm_meta.job_id,
                },
            )
            return LLMResult(task=task, ok=True, data=data, provider_metadata=provider_result.provider_metadata or None)
        except Exception as exc:  # noqa: BLE001
            logger.exception("LLM_TASK_FAILED", extra={"task": task, "provider": provider_name, "status": "failed"})
            return self._error_result(task, provider_result, str(exc))

    @staticmethod
    def _stub_result(task: TaskName) -> LLMResult:
        return LLMResult(task=task, ok=False, error={"kind": "NON_LIVE", "message": "non_live_mode"})

    @staticmethod
    def _controlled_routing_error(*, task: TaskName, reason: str) -> LLMResult:
        return LLMResult(
            task=task,
            ok=False,
            error={"kind": "ROUTING_ERROR", "message": f"structured_provider_unavailable: {reason}"},
        )

    @staticmethod
    def _error_result(task: TaskName, provider_result: CoreLLMResult, fallback_message: str) -> LLMResult:
        kind = provider_result.error.type if provider_result.error else "UNKNOWN"
        message = provider_result.error.message_redacted if provider_result.error else fallback_message
        return LLMResult(task=task, ok=False, error={"kind": kind, "message": message})

    def _select_provider_for_task(self, task: TaskName) -> tuple[LLMProvider, ProviderRoutingDecision]:
        routing = select_provider_path(task)
        if not routing.structured_provider_used:
            return self.provider, routing

        if self._structured_runtime_provider is None:
            self._structured_runtime_provider = GeminiStructuredProvider(settings=self.settings)
        return self._structured_runtime_provider, routing

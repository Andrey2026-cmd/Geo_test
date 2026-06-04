from __future__ import annotations

import json
import logging
import time
from typing import Any, Optional

from src.llm.providers.gemini_structured_contract_support import resolve_response_schema, validate_payload_for_task
from .gemini_structured_support import (
    build_generation_config,
    build_user_content,
    extract_payload,
    generative_models,
    get_model_client,
)

from ...settings import load_settings
from ..vertex.vertex_errors import build_error_result, classify_provider_exception
from ..core.request import LLMRequest
from ..core.result import LLMResult

logger = logging.getLogger(__name__)


class GeminiStructuredProvider:
    provider_name = "gemini_structured"

    def __init__(self, *, settings=None, timeout_s: float = 120.0) -> None:
        runtime_settings = settings or load_settings()
        self.project = runtime_settings.vertex_project
        self.location = runtime_settings.vertex_location or "us-central1"
        self.model = runtime_settings.vertex_text_model or runtime_settings.llm_model
        self.timeout_s = timeout_s
        self._retry_backoff_seconds = max(0.0, float(getattr(runtime_settings, "gemini_retry_backoff_seconds", 2.0) or 2.0))
        self._model_client: Any = None

    def generate(self, request: LLMRequest) -> LLMResult:
        started = time.perf_counter()
        retries = max(0, request.max_retries)
        last_result: Optional[LLMResult] = None

        for attempt in range(retries + 1):
            result = self._generate_once(request=request, started=started, retry_count=attempt)
            if result.status == "ok":
                return result
            last_result = result
            if not result.error or not result.error.retriable:
                break
            if attempt < retries:
                time.sleep(self._retry_delay_seconds(attempt))

        return last_result or self._error_result(
            started=started,
            retry_count=retries,
            model=self.model,
            error_type="unknown",
            message="Unknown Gemini structured generation failure",
            retriable=False,
        )

    def _generate_once(self, *, request: LLMRequest, started: float, retry_count: int) -> LLMResult:
        try:
            timeout_s = float(request.timeout_s or self.timeout_s)
            schema, contract_kind = resolve_response_schema(request)
            response_mime_type = "application/json"

            logger.info(
                "GEMINI_STRUCTURED_PROVIDER_INVOKED",
                extra={
                    "provider": self.provider_name,
                    "model": self.model,
                    "task": request.task,
                    "response_schema_attached": True,
                    "response_mime_type": response_mime_type,
                    "timeout_s": timeout_s,
                    "contract_kind": contract_kind,
                },
            )

            response = self._invoke_model(
                request=request,
                response_schema=schema,
                response_mime_type=response_mime_type,
                timeout_s=timeout_s,
            )

            payload = self._extract_payload(response, contract_kind=contract_kind)
            output = self._validate_payload_for_task(request=request, payload=payload)

            logger.info(
                "GEMINI_STRUCTURED_VALIDATION_SUCCESS",
                extra={
                    "provider": self.provider_name,
                    "model": self.model,
                },
            )

            return LLMResult(
                status="ok",
                text=json.dumps(output, ensure_ascii=False),
                structured_data=output,
                provider=self.provider_name,
                model=self.model,
                latency_ms=int((time.perf_counter() - started) * 1000),
                retry_count=retry_count,
                usage=None,
                provider_metadata={
                    "execution_path": "gemini_direct_structured_generate_content",
                    "response_schema_attached": True,
                    "response_mime_type": response_mime_type,
                    "backend_validation": "json_object_only",
                    "runtime_contract_version": "vertex_structured_contract_v2_direct",
                    "contract_kind": contract_kind,
                },
            )
        except Exception as exc:  # noqa: BLE001
            error_result = self._classify_exception(exc=exc, started=started, retry_count=retry_count, model=self.model)
            logger.exception(
                "GEMINI_STRUCTURED_PROVIDER_ERROR",
                extra={
                    "provider": self.provider_name,
                    "model": self.model,
                    "task": request.task,
                    "retry_count": retry_count,
                    "exception_class": type(exc).__name__,
                    "error_type": error_result.error.type if error_result.error else "unknown",
                    "retriable": bool(getattr(error_result.error, "retriable", False)) if error_result.error else False,
                    "http_status": getattr(error_result.error, "http_status", None) if error_result.error else None,
                    "error_summary": getattr(error_result.error, "message_redacted", str(exc)[:200]) if error_result.error else str(exc)[:200],
                },
            )
            return error_result

    def _invoke_model(
        self,
        *,
        request: LLMRequest,
        response_schema: dict[str, Any],
        response_mime_type: str,
        timeout_s: float,
    ) -> Any:
        model = self._get_model_client()
        generation_config = build_generation_config(
            response_schema=response_schema,
            response_mime_type=response_mime_type,
            temperature=request.temperature,
        )
        user_content = build_user_content(request)

        try:
            return model.generate_content(
                user_content,
                generation_config=generation_config,
                stream=False,
                request_options={"timeout": timeout_s},
            )
        except TypeError:
            return model.generate_content(
                user_content,
                generation_config=generation_config,
                stream=False,
            )

    def _get_model_client(self) -> Any:
        self._model_client = get_model_client(
            cached_client=self._model_client,
            project=self.project,
            location=self.location,
            model=self.model,
        )
        return self._model_client

    def _extract_payload(self, response: Any, *, contract_kind: str) -> dict[str, Any]:
        return extract_payload(response, contract_kind=contract_kind)

    def _validate_payload_for_task(self, *, request: LLMRequest, payload: dict[str, Any]) -> dict[str, Any]:
        return validate_payload_for_task(request=request, payload=payload)

    def _classify_exception(self, *, exc: Exception, started: float, retry_count: int, model: str) -> LLMResult:
        return classify_provider_exception(
            exc=exc,
            started=started,
            retry_count=retry_count,
            model=model,
            provider_name=self.provider_name,
        )

    def _error_result(
        self,
        *,
        started: float,
        retry_count: int,
        model: str,
        error_type: str,
        message: str,
        retriable: bool,
        http_status: int | None = None,
    ) -> LLMResult:
        return build_error_result(
            started=started,
            retry_count=retry_count,
            model=model,
            provider_name=self.provider_name,
            error_type=error_type,
            message=message,
            retriable=retriable,
            http_status=http_status,
        )

    def _retry_delay_seconds(self, attempt: int) -> float:
        return self._retry_backoff_seconds * (2 ** attempt)


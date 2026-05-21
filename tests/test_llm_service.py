from __future__ import annotations

import asyncio
from types import SimpleNamespace

from src.llm.core.result import LLMResult as CoreLLMResult
from src.llm.llm_base_contracts import LLMMeta
from src.llm.llm_service import LLMService


class _FakeProvider:
    provider_name = "fake"

    def __init__(self, result: CoreLLMResult) -> None:
        self.result = result
        self.requests = []

    def generate(self, request):
        self.requests.append(request)
        return self.result


class _FakeTaskModule:
    @staticmethod
    def build_provider_request(payload, meta):
        return SimpleNamespace(
            model=payload["model"],
            instructions="test instructions",
            input="test input",
            media_inputs=[],
            context={"payload": payload, "trace_id": meta.trace_id},
            structured_output=None,
            tool_capabilities=[],
            provider_metadata={"task_test": True},
        )

    @staticmethod
    def parse_provider_response(result):
        return result.structured_data or {"parsed": True}


def _settings(*, mode: str = "stub", model: str = "gemini-test"):
    return SimpleNamespace(llm_gateway_mode=mode, llm_model=model)


def test_llm_service_returns_non_live_result_without_provider_call() -> None:
    provider = _FakeProvider(CoreLLMResult(status="ok", structured_data={"ok": True}))
    service = LLMService(provider=provider, settings=_settings(mode="stub"))

    final = asyncio.run(service.run("geo_intake_task", payload={}))

    assert final.ok is False
    assert final.error == {"kind": "NON_LIVE", "message": "non_live_mode"}
    assert provider.requests == []


def test_llm_service_executes_registered_task_with_explicit_provider(monkeypatch) -> None:
    provider = _FakeProvider(CoreLLMResult(status="ok", structured_data={"decision": "ok"}, provider_metadata={"p": 1}))
    service = LLMService(provider=provider, settings=_settings(mode="live", model="gemini-live"))

    monkeypatch.setattr("src.llm.llm_service.get_task_implementation", lambda task: _FakeTaskModule)
    monkeypatch.setattr(
        "src.llm.llm_service.resolve_task_provider",
        lambda **kwargs: (provider, SimpleNamespace(path_name="default", structured_provider_used=False), None),
    )

    result = asyncio.run(service.run("geo_intake_task", payload={"input_text": "Carrara"}, meta=LLMMeta(trace_id="t-1")))

    assert result.ok is True
    assert result.data == {"decision": "ok"}
    assert result.provider_metadata == {"p": 1}
    assert len(provider.requests) == 1
    assert provider.requests[0].model == "gemini-live"
    assert provider.requests[0].metadata["trace_id"] == "t-1"


def test_llm_service_returns_controlled_routing_error_when_provider_resolution_fails(monkeypatch) -> None:
    provider = _FakeProvider(CoreLLMResult(status="ok", structured_data={"ignored": True}))
    service = LLMService(provider=provider, settings=_settings(mode="live"))

    monkeypatch.setattr("src.llm.llm_service.resolve_task_provider", lambda **kwargs: (_ for _ in ()).throw(RuntimeError("boom")))

    result = asyncio.run(service.run("geo_intake_task", payload={}))

    assert result.ok is False
    assert result.error == {"kind": "ROUTING_ERROR", "message": "structured_provider_unavailable: boom"}

from src.llm.core.request import LLMRequest
from src.llm.core.result import LLMError
from src.llm.core.result import LLMResult
from src.llm.providers.gemini_structured_provider import GeminiStructuredProvider


class _FakeModel:
    def __init__(self, response) -> None:
        self._response = response

    def generate_content(self, *_args, **_kwargs):
        return self._response


def test_gemini_structured_provider_uses_explicit_schema_when_present(monkeypatch) -> None:
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.resolve_response_schema",
        lambda _request: ({"type": "OBJECT"}, "geo_intake_task"),
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.build_generation_config",
        lambda **kwargs: kwargs,
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.build_user_content",
        lambda _request: "content",
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.extract_payload",
        lambda _response, contract_kind: {"intent": "run", "raw_text": "Carrara", "region_candidates": [], "needs_clarification": False, "confirmation_text": "ok"},
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.validate_payload_for_task",
        lambda **kwargs: kwargs["payload"],
    )

    provider = GeminiStructuredProvider(settings=type("S", (), {"vertex_project": "p", "vertex_location": "loc", "vertex_text_model": "m", "llm_model": "m"})())
    provider._model_client = _FakeModel(object())

    result = provider.generate(LLMRequest(task="geo_intake_task", input="prompt", max_retries=0))

    assert result.status == "ok"
    assert result.provider == "gemini_structured"
    assert result.provider_metadata["contract_kind"] == "geo_intake_task"


def test_gemini_structured_provider_returns_error_result_when_model_raises(monkeypatch) -> None:
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.resolve_response_schema",
        lambda _request: ({"type": "OBJECT"}, "geo_intake_task"),
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.build_generation_config",
        lambda **kwargs: kwargs,
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.build_user_content",
        lambda _request: "content",
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.classify_provider_exception",
        lambda **kwargs: LLMResult(
            status="error",
            provider="gemini_structured",
            model=kwargs["model"],
            retry_count=kwargs["retry_count"],
            error=type("Err", (), {"retriable": False, "type": "provider_error"})(),
        ),
    )

    class _BrokenModel:
        def generate_content(self, *_args, **_kwargs):
            raise RuntimeError("boom")

    provider = GeminiStructuredProvider(settings=type("S", (), {"vertex_project": "p", "vertex_location": "loc", "vertex_text_model": "m", "llm_model": "m"})())
    provider._model_client = _BrokenModel()

    result = provider.generate(LLMRequest(task="geo_intake_task", input="prompt", max_retries=0))

    assert result.status == "error"
    assert result.provider == "gemini_structured"


def test_gemini_structured_provider_retries_with_backoff_for_retriable_errors(monkeypatch) -> None:
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.resolve_response_schema",
        lambda _request: ({"type": "OBJECT"}, "geo_intake_task"),
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.build_generation_config",
        lambda **kwargs: kwargs,
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.build_user_content",
        lambda _request: "content",
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.extract_payload",
        lambda _response, contract_kind: {
            "intent": "run",
            "raw_text": "Carrara",
            "region_candidates": [],
            "needs_clarification": False,
            "confirmation_text": "ok",
        },
    )
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.validate_payload_for_task",
        lambda **kwargs: kwargs["payload"],
    )

    sleep_calls: list[float] = []
    monkeypatch.setattr(
        "src.llm.providers.gemini_structured_provider.time.sleep",
        lambda seconds: sleep_calls.append(seconds),
    )

    class _RetriableModel:
        def __init__(self) -> None:
            self.calls = 0

        def generate_content(self, *_args, **_kwargs):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("rate limited")
            return object()

    provider = GeminiStructuredProvider(
        settings=type(
            "S",
            (),
            {
                "vertex_project": "p",
                "vertex_location": "loc",
                "vertex_text_model": "m",
                "llm_model": "m",
                "gemini_retry_backoff_seconds": 1.5,
            },
        )()
    )
    provider._model_client = _RetriableModel()
    monkeypatch.setattr(
        provider,
        "_classify_exception",
        lambda **kwargs: LLMResult(
            status="error",
            provider="gemini_structured",
            model=kwargs["model"],
            retry_count=kwargs["retry_count"],
            error=LLMError(
                type="rate_limit",
                message_redacted="429",
                retriable=True,
            ),
        ),
    )

    result = provider.generate(LLMRequest(task="geo_intake_task", input="prompt", max_retries=1))

    assert result.status == "ok"
    assert sleep_calls == [1.5]

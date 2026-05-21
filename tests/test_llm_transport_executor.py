from pydantic import BaseModel

from src.llm.core.result import LLMResult
from src.llm.transport.executor import LLMTransportExecutor


class _Schema(BaseModel):
    answer: str
    confidence: float
    missing: list[str]


class _Provider:
    provider_name = "fake"

    def __init__(self, result: LLMResult) -> None:
        self._result = result

    def generate(self, _request):
        return self._result


def test_transport_executor_accepts_strict_structured_output(monkeypatch) -> None:
    monkeypatch.setattr(
        "src.llm.transport.executor.get_schema",
        lambda _task: (_Schema, "v1", None),
    )

    provider = _Provider(
        LLMResult(
            status="ok",
            provider="fake",
            model="test-model",
            text='{"answer":"ok","confidence":0.9,"missing":[]}',
            structured_data={"answer": " ok ", "confidence": 0.9, "missing": []},
        )
    )

    result = LLMTransportExecutor(provider).run("task", "prompt")

    assert result.status == "success"
    assert result.data["answer"] == "ok"
    assert result.attempt == "strict"


def test_transport_executor_falls_back_to_soft_json_parse(monkeypatch) -> None:
    monkeypatch.setattr(
        "src.llm.transport.executor.get_schema",
        lambda _task: (_Schema, "v1", None),
    )

    class _FallbackProvider:
        provider_name = "fake"

        def __init__(self) -> None:
            self._calls = 0

        def generate(self, _request):
            self._calls += 1
            if self._calls == 1:
                return LLMResult(
                    status="ok",
                    provider="fake",
                    model="test-model",
                    text="not-json",
                    structured_data={"answer": "", "confidence": "bad", "missing": []},
                )
            return LLMResult(
                status="ok",
                provider="fake",
                model="test-model",
                text='{"answer":"soft","confidence":0.4,"missing":["x"]}',
            )

    result = LLMTransportExecutor(_FallbackProvider()).run("task", "prompt")

    assert result.status == "partial"
    assert result.attempt == "soft"
    assert result.data["answer"] == "soft"

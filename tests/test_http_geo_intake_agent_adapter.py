from types import SimpleNamespace

import pytest

from src.adapters.ai.geo_intake_service.http_geo_intake_agent_adapter import HttpGeoIntakeAgentAdapter


class _FakeResponse:
    def __init__(self, payload: dict, *, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self) -> dict:
        return self._payload


class _FakeAsyncClient:
    calls: list[dict] = []

    def __init__(self, *args, **kwargs) -> None:
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def post(self, url: str, *, json: dict, headers: dict) -> _FakeResponse:
        self.__class__.calls.append({"url": url, "json": json, "headers": headers})
        return _FakeResponse(
            {
                "status": "ok",
                "contract_version": "v1",
                "correlation_id": json["correlation_id"],
                "result": {
                    "intent": "show_chunk_map",
                    "raw_text": "Carrara",
                    "region_candidates": [
                        {
                            "display_name": "Carrara",
                            "official_name": "Carrara",
                            "state": "QLD",
                            "confidence": 0.91,
                            "source": "geo_intake_agent",
                        }
                    ],
                    "chunk_ids": [],
                    "selection_mode": None,
                    "selected_fragment_index": None,
                    "selected_parcel_query": None,
                    "needs_clarification": False,
                    "confirmation_text": "Carrara",
                },
            }
        )


@pytest.mark.asyncio
async def test_http_geo_intake_agent_adapter_maps_response(monkeypatch):
    monkeypatch.setattr("src.adapters.ai.shared_agent_http.httpx.AsyncClient", _FakeAsyncClient)
    monkeypatch.setattr(
        "src.adapters.ai.shared_agent_http.id_token.fetch_id_token",
        lambda _request, _audience: "agent-token",
    )
    _FakeAsyncClient.calls = []
    adapter = HttpGeoIntakeAgentAdapter(
        settings=SimpleNamespace(
            geo_intake_agent_service_url="https://intake.run.app",
            geo_intake_agent_audience="https://intake.run.app",
            geo_agent_request_timeout_seconds=30,
            geo_agent_max_retries=1,
        )
    )

    result = await adapter.interpret("Carrara")

    assert result.intent == "show_chunk_map"
    assert result.region_candidates[0].official_name == "Carrara"
    assert _FakeAsyncClient.calls[0]["headers"]["Authorization"] == "Bearer agent-token"
    assert _FakeAsyncClient.calls[0]["json"]["payload"]["raw_text"] == "Carrara"

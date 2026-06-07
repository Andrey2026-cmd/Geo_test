from __future__ import annotations

from google.genai import types
import pytest

from src.adk_agents.geo_intake_agent.contracts import GeoIntakeAgentOutput
from src.adk_agents.shared_execution import build_json_content, run_root_agent


class _FakeEvent:
    def __init__(self, text: str) -> None:
        self.content = types.Content(role="model", parts=[types.Part.from_text(text=text)])


class _FakeRunner:
    created = []
    last_kwargs = None

    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.closed = False
        self.__class__.created.append(self)

    async def run_async(self, **kwargs):
        self.__class__.last_kwargs = kwargs
        yield _FakeEvent(
            GeoIntakeAgentOutput(
                intent="show_chunk_map",
                raw_text="Carrara",
                region_candidates=[],
                chunk_ids=[],
                selection_mode=None,
                selected_fragment_index=None,
                selected_parcel_query=None,
                needs_clarification=False,
                confirmation_text="Carrara",
            ).model_dump_json()
        )

    async def close(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_run_root_agent_returns_validated_structured_output(monkeypatch):
    monkeypatch.setattr("src.adk_agents.shared_execution.Runner", _FakeRunner)
    monkeypatch.setattr("src.adk_agents.shared_execution.InMemorySessionService", lambda: "session-service")
    _FakeRunner.created = []
    _FakeRunner.last_kwargs = None

    result = await run_root_agent(
        agent="root-agent",
        app_name="test-agent-service",
        user_id="user-1",
        payload_content=types.Content(role="user", parts=[types.Part.from_text(text="hello")]),
        output_schema=GeoIntakeAgentOutput,
    )

    assert result["intent"] == "show_chunk_map"
    assert _FakeRunner.created[0].kwargs["agent"] == "root-agent"
    assert _FakeRunner.created[0].kwargs["session_service"] == "session-service"
    assert _FakeRunner.last_kwargs["user_id"] == "user-1"
    assert _FakeRunner.last_kwargs["new_message"].parts[0].text == "hello"
    assert _FakeRunner.created[0].closed is True


def test_build_json_content_adds_text_and_inline_image_parts():
    content = build_json_content(
        {"scope_id": "chunk-1", "constraints": {"max": 24}},
        image_bytes=b"image-bytes",
        image_mime_type="image/png",
    )

    assert content.role == "user"
    assert len(content.parts) == 2
    assert content.parts[0].text == '{"scope_id":"chunk-1","constraints":{"max":24}}'
    assert content.parts[1].inline_data.mime_type == "image/png"
    assert content.parts[1].inline_data.data == b"image-bytes"

import pytest

from src.runtime_agents.geo_intake_agent.llm_geo_intake_agent import LLMGeoIntakeAgent


class _FakeLLMService:
    def __init__(self, result):
        self._result = result

    async def run(self, *_args, **_kwargs):
        return self._result


@pytest.mark.asyncio
async def test_llm_geo_intake_agent_maps_candidates():
    agent = LLMGeoIntakeAgent(
        llm_service=_FakeLLMService(
            type(
                "Result",
                (),
                {
                    "ok": True,
                    "data": {
                        "intent": "show_chunk_map",
                        "raw_text": "Carara",
                        "region_candidates": [
                            {
                                "display_name": "Carara",
                                "official_name": "Carrara",
                                "state": "QLD",
                                "confidence": 0.88,
                                "source": "geo_intake_agent",
                            }
                        ]
                    },
                    "error": None,
                },
            )()
        )
    )

    interpretation = await agent.interpret("Carara")

    assert interpretation.intent == "show_chunk_map"
    assert len(interpretation.region_candidates) == 1
    assert interpretation.region_candidates[0].official_name == "Carrara"
    assert interpretation.region_candidates[0].confidence == 0.88


@pytest.mark.asyncio
async def test_llm_geo_intake_agent_normalizes_long_state_name():
    agent = LLMGeoIntakeAgent(
        llm_service=_FakeLLMService(
            type(
                "Result",
                (),
                {
                    "ok": True,
                    "data": {
                        "intent": "show_chunk_map",
                        "raw_text": "Carrara",
                        "region_candidates": [
                            {
                                "display_name": "Carrara",
                                "official_name": "Carrara",
                                "state": "Queensland",
                                "confidence": 0.91,
                                "source": "geo_intake_agent",
                            }
                        ]
                    },
                    "error": None,
                },
            )()
        )
    )

    interpretation = await agent.interpret("Carrara")

    assert interpretation.region_candidates[0].state == "QLD"


@pytest.mark.asyncio
async def test_llm_geo_intake_agent_forces_run_chunks_when_text_contains_russian_chunk_reference():
    agent = LLMGeoIntakeAgent(
        llm_service=_FakeLLMService(
            type(
                "Result",
                (),
                {
                    "ok": True,
                    "data": {
                        "intent": "show_chunk_map",
                        "raw_text": "Coombabah 18 чанк",
                        "region_candidates": [
                            {
                                "display_name": "Coombabah",
                                "official_name": "Coombabah",
                                "state": "QLD",
                                "confidence": 0.95,
                                "source": "geo_intake_agent",
                            }
                        ],
                        "chunk_ids": [],
                        "needs_clarification": False,
                        "confirmation_text": "ok",
                    },
                    "error": None,
                },
            )()
        )
    )

    interpretation = await agent.interpret("Coombabah 18 чанк")

    assert interpretation.intent == "run_chunks"
    assert interpretation.chunk_ids == [18]

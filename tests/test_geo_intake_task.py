import json

from src.llm.core.result import LLMResult
from src.llm.tasks.geo_intake_task import parse_provider_response


def test_parse_provider_response_normalizes_long_state_name_before_validation() -> None:
    result = LLMResult(
        status="ok",
        text=json.dumps(
            {
                "intent": "new_task",
                "raw_text": "Carrara",
                "region_candidates": [
                    {
                        "display_name": "Carrara",
                        "official_name": "Carrara",
                        "state": "Queensland",
                        "confidence": 0.93,
                        "source": "geo_intake_agent",
                    }
                ],
                "needs_clarification": False,
                "confirmation_text": "I found the official region 'Carrara, QLD'.",
            }
        ),
    )

    parsed = parse_provider_response(result)

    assert parsed["region_candidates"][0]["state"] == "QLD"

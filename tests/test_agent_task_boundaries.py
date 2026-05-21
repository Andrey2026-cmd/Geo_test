from src.llm.tasks.geo_intake_task import build_provider_request as build_geo_intake_request
from src.llm.tasks.geo_vision_analysis_task import build_provider_request as build_geo_vision_request


def test_geo_intake_task_hardcodes_agent_identity_and_scope_boundaries():
    request = build_geo_intake_request({"raw_text": "tell me about london"}, None)

    assert "You are geo_intake_agent" in request.instructions
    assert "not a Wikipedia-style knowledge bot" in request.instructions
    assert "interpret incoming Telegram text only in the context of the GeoProperty Scout QLD project" in request.instructions
    assert "you are not a general assistant" in request.instructions
    assert "you do not orchestrate backend processing" in request.instructions


def test_geo_vision_task_hardcodes_agent_identity_and_scope_boundaries():
    request = build_geo_vision_request(
        {
            "fragment_context": {
                "system_instruction": "Detect neglected property signals.",
                "feature_catalog": [],
                "vision_rules": [],
                "analysis_parcel_ids": ["parcel-1"],
                "deferred_parcel_ids": [],
            },
            "image_bytes": b"img",
            "image_mime_type": "image/jpeg",
        },
        None,
    )

    assert "You are geo_vision_analysis_agent" in request.instructions
    assert "stage-1 candidate screening" in request.instructions
    assert "you do not orchestrate backend processing" in request.instructions
    assert "you do not write to Google Sheets" in request.instructions
    assert "you are not a general visual assistant" in request.instructions

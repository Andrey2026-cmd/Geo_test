from src.llm.tasks.geo_vision_analysis_task import build_provider_request


def test_geo_vision_analysis_task_propagates_timeout_to_provider_request() -> None:
    request = build_provider_request(
        {
            "fragment_context": {
                "fragment_id": "fragment-1",
                "analysis_parcel_ids": ["parcel-1"],
                "deferred_parcel_ids": [],
                "feature_catalog": [],
                "vision_rules": [],
                "system_instruction": "Inspect the image.",
            },
            "image_bytes": b"jpeg-bytes",
            "image_mime_type": "image/jpeg",
            "model": "gemini-test",
            "timeout_s": 45,
        },
        _meta=None,
    )

    assert request.timeout_s == 45

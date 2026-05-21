from src.llm.tasks.geo_vision_analysis_task import build_provider_request


def test_geo_vision_analysis_task_uses_stage1_prompt_by_default() -> None:
    request = build_provider_request(
        {
            "fragment_context": {
                "fragment_id": "fragment-1",
                "analysis_parcel_ids": ["parcel-1"],
                "deferred_parcel_ids": [],
                "feature_catalog": [
                    {
                        "feature_key": "green_pool",
                        "feature_label": "Green pool",
                        "category": "pool",
                        "enabled": True,
                        "stage1_enabled": True,
                        "stage2_enabled": False,
                    },
                    {
                        "feature_key": "broken_fence",
                        "feature_label": "Broken fence",
                        "category": "maintenance",
                        "enabled": True,
                        "stage1_enabled": False,
                        "stage2_enabled": True,
                    },
                ],
            },
            "image_bytes": b"jpeg-bytes",
            "image_mime_type": "image/jpeg",
        },
        _meta=None,
    )

    assert request.context["analysis_stage"] == "stage1_screening"
    assert "STAGE 1: CANDIDATE SCREENING" in request.instructions
    assert "green_pool" in request.input
    assert "broken_fence" not in request.input


def test_geo_vision_analysis_task_uses_stage2_prompt_when_requested() -> None:
    request = build_provider_request(
        {
            "analysis_stage": "stage2_detailed_review",
            "fragment_context": {
                "fragment_id": "fragment-2",
                "analysis_parcel_ids": ["parcel-1"],
                "deferred_parcel_ids": [],
                "feature_catalog": [
                    {
                        "feature_key": "green_pool",
                        "feature_label": "Green pool",
                        "category": "pool",
                        "enabled": True,
                        "stage1_enabled": True,
                        "stage2_enabled": False,
                    },
                    {
                        "feature_key": "broken_fence",
                        "feature_label": "Broken fence",
                        "category": "maintenance",
                        "enabled": True,
                        "stage1_enabled": False,
                        "stage2_enabled": True,
                    },
                ],
            },
            "image_bytes": b"jpeg-bytes",
            "image_mime_type": "image/jpeg",
        },
        _meta=None,
    )

    assert request.context["analysis_stage"] == "stage2_detailed_review"
    assert "STAGE 2: DETAILED CANDIDATE PARCEL REVIEW" in request.instructions
    assert "broken_fence" in request.input
    assert "green_pool" not in request.input

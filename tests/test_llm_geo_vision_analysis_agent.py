import pytest

from src.domain.geo import Coordinate, MapFragment
from src.domain.imagery import ImageryFrame
from src.domain.vision_config import VisionFeatureCatalogEntry, VisionPromptConfig
from src.runtime_agents.geo_vision_analysis_agent.llm_geo_vision_analysis_agent import LLMGeoVisionAnalysisAgent


class _FakePromptConfigProvider:
    async def load_config(self) -> VisionPromptConfig:
        return VisionPromptConfig(
            features=[
                VisionFeatureCatalogEntry(
                    feature_key="green_pool",
                    feature_label="Green pool",
                    category="pool",
                    enabled=True,
                    stage1_enabled=True,
                    stage2_enabled=False,
                    prompt_description="Look for green or black pools.",
                    examples="Green algae pool",
                    negative_examples="Clean blue pool",
                    annotation_label="Green pool",
                    score_weight=30,
                    min_confidence=0.7,
                ),
                VisionFeatureCatalogEntry(
                    feature_key="broken_fence",
                    feature_label="Broken fence",
                    category="maintenance",
                    enabled=True,
                    stage1_enabled=False,
                    stage2_enabled=True,
                    prompt_description="Look for collapsed fencing.",
                    examples="Collapsed fence panels",
                    negative_examples="Healthy boundary fence",
                    annotation_label="Broken fence",
                    score_weight=12,
                    min_confidence=0.7,
                )
            ],
            rules=[],
        )


class _FakeLLMService:
    def __init__(self) -> None:
        self.calls = []

    async def run(self, task, payload, meta=None):
        self.calls.append((task, payload))
        stage = payload.get("analysis_stage")
        if stage == "stage2_detailed_review":
            parcel_id = "parcel-1"
            feature_key = "broken_fence"
            evidence = "Fence is visibly collapsed."
        else:
            parcel_id = "parcel-1"
            feature_key = "green_pool"
            evidence = "Pool appears green and unmanaged."
        return type(
            "Result",
            (),
            {
                "ok": True,
                "data": {
                    "fragment_id": "fragment-1",
                    "analysis_status": "ok",
                    "parcels": [
                        {
                            "parcel_id": parcel_id,
                            "findings": [
                                {
                                    "feature_key": feature_key,
                                    "confidence": 0.82,
                                    "evidence_description": evidence,
                                    "image_zone": {"x": 10, "y": 20, "width": 120, "height": 90},
                                    "is_ambiguous": False,
                                },
                                {
                                    "feature_key": "unknown_feature",
                                    "confidence": 0.9,
                                    "evidence_description": "Should be ignored.",
                                    "image_zone": {"x": 1, "y": 2, "width": 3, "height": 4},
                                },
                            ],
                        },
                        {
                            "parcel_id": "edge-parcel",
                            "findings": [
                                {
                                    "feature_key": "green_pool",
                                    "confidence": 0.95,
                                    "evidence_description": "Should be ignored because parcel is deferred.",
                                    "image_zone": {"x": 1, "y": 2, "width": 3, "height": 4},
                                }
                            ],
                        },
                    ],
                },
                "error": None,
            },
        )()


@pytest.mark.asyncio
async def test_llm_geo_vision_agent_filters_unknown_and_deferred_findings():
    llm_service = _FakeLLMService()
    agent = LLMGeoVisionAnalysisAgent(
        llm_service=llm_service,
        prompt_config_provider=_FakePromptConfigProvider(),
    )
    frame = ImageryFrame(
        fragment_id="fragment-1",
        image_uri="https://example.com/image.jpg",
        provider="test",
        content_type="image/jpeg",
        image_bytes=b"image-bytes",
        width_px=1600,
        height_px=1600,
    )
    fragment = MapFragment(
        fragment_id="fragment-1",
        region_id="LOC123",
        parcel_ids=["parcel-1", "edge-parcel"],
        analysis_parcel_ids=["parcel-1"],
        deferred_parcel_ids=["edge-parcel"],
        bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
        bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
        target_width_px=1600,
        target_height_px=1600,
    )

    findings = await agent.analyze(frame, fragment, analysis_stage="stage1_screening")

    assert len(findings) == 1
    assert findings[0].parcel_id == "parcel-1"
    assert findings[0].feature.feature_key == "green_pool"
    assert llm_service.calls[0][0] == "geo_vision_analysis_task"
    assert llm_service.calls[0][1]["image_bytes"] == b"image-bytes"
    assert llm_service.calls[0][1]["analysis_stage"] == "stage1_screening"
    assert [item["feature_key"] for item in llm_service.calls[0][1]["fragment_context"]["feature_catalog"]] == ["green_pool"]


@pytest.mark.asyncio
async def test_llm_geo_vision_agent_can_run_stage2_detailed_review():
    llm_service = _FakeLLMService()
    agent = LLMGeoVisionAnalysisAgent(
        llm_service=llm_service,
        prompt_config_provider=_FakePromptConfigProvider(),
    )
    frame = ImageryFrame(
        fragment_id="fragment-1",
        image_uri="https://example.com/image.jpg",
        provider="test",
        content_type="image/jpeg",
        image_bytes=b"image-bytes",
        width_px=1600,
        height_px=1600,
    )
    fragment = MapFragment(
        fragment_id="fragment-1",
        region_id="LOC123",
        parcel_ids=["parcel-1"],
        analysis_parcel_ids=["parcel-1"],
        deferred_parcel_ids=[],
        bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
        bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
        target_width_px=1600,
        target_height_px=1600,
    )

    await agent.analyze(frame, fragment, analysis_stage="stage2_detailed_review")

    assert llm_service.calls[0][1]["analysis_stage"] == "stage2_detailed_review"
    assert [item["feature_key"] for item in llm_service.calls[0][1]["fragment_context"]["feature_catalog"]] == ["broken_fence"]

from types import SimpleNamespace

import pytest

from src.adapters.ai.geo_vision_analysis_service.http_geo_vision_analysis_agent_adapter import (
    HttpGeoVisionAnalysisAgentAdapter,
)
from src.domain.geo import Coordinate, MapFragment
from src.domain.imagery import ImageryFrame
from src.domain.vision_config import VisionFeatureCatalogEntry, VisionPromptConfig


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
                ),
            ],
            rules=[],
        )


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
                    "fragment_id": "fragment-1",
                    "analysis_status": "ok",
                    "parcels": [
                        {
                            "parcel_id": "parcel-1",
                            "findings": [
                                {
                                    "feature_key": "green_pool",
                                    "confidence": 0.82,
                                    "evidence_description": "Pool appears green and unmanaged.",
                                    "image_zone": {"x": 10, "y": 20, "width": 120, "height": 90},
                                    "is_ambiguous": False,
                                },
                                {
                                    "feature_key": "unknown_feature",
                                    "confidence": 0.91,
                                    "evidence_description": "Should be ignored.",
                                    "image_zone": {"x": 1, "y": 2, "width": 3, "height": 4},
                                    "is_ambiguous": False,
                                },
                            ],
                            "parcel_summary": "Candidate parcel.",
                            "analysis_confidence": 0.81,
                        },
                        {
                            "parcel_id": "edge-parcel",
                            "findings": [
                                {
                                    "feature_key": "green_pool",
                                    "confidence": 0.95,
                                    "evidence_description": "Should be ignored because parcel is deferred.",
                                    "image_zone": {"x": 1, "y": 2, "width": 3, "height": 4},
                                    "is_ambiguous": False,
                                }
                            ],
                            "parcel_summary": "Deferred parcel.",
                            "analysis_confidence": 0.7,
                        },
                    ],
                },
            }
        )


@pytest.mark.asyncio
async def test_http_geo_vision_analysis_agent_adapter_maps_response(monkeypatch):
    monkeypatch.setattr("src.adapters.ai.shared_agent_http.httpx.AsyncClient", _FakeAsyncClient)
    monkeypatch.setattr(
        "src.adapters.ai.shared_agent_http.id_token.fetch_id_token",
        lambda _request, _audience: "agent-token",
    )
    _FakeAsyncClient.calls = []
    adapter = HttpGeoVisionAnalysisAgentAdapter(
        settings=SimpleNamespace(
            geo_vision_analysis_agent_service_url="https://vision.run.app",
            geo_vision_analysis_agent_audience="https://vision.run.app",
            geo_agent_request_timeout_seconds=30,
            geo_agent_max_retries=1,
            vision_analysis_timeout_seconds=60,
        ),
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

    findings = await adapter.analyze(frame, fragment, analysis_stage="stage1_screening")

    assert len(findings) == 1
    assert findings[0].parcel_id == "parcel-1"
    assert findings[0].feature.feature_key == "green_pool"
    assert _FakeAsyncClient.calls[0]["headers"]["Authorization"] == "Bearer agent-token"
    assert _FakeAsyncClient.calls[0]["json"]["payload"]["analysis_stage"] == "stage1_screening"
    assert _FakeAsyncClient.calls[0]["json"]["payload"]["image_bytes_base64"] == "aW1hZ2UtYnl0ZXM="
    assert [
        item["feature_key"] for item in _FakeAsyncClient.calls[0]["json"]["payload"]["fragment_context"]["feature_catalog"]
    ] == ["green_pool"]

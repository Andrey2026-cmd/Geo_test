from types import SimpleNamespace

import pytest

from src.adapters.ai.geo_spatial_planning_service.http_geo_spatial_planning_agent_adapter import (
    HttpGeoSpatialPlanningAgentAdapter,
)
from src.domain.geo import Coordinate, SpatialPlanningParcelCatalogEntry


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
                    "planning_mode": json["payload"]["planning_mode"],
                    "chunks": [
                        {
                            "chunk_id": "chunk_001",
                            "assigned_parcel_ids": ["parcel-1"],
                            "reason": "Grouped by backend-valid visual cohesion.",
                        }
                    ],
                    "fragments": [],
                    "unassigned_parcel_ids": [],
                    "warnings": [],
                },
            }
        )


@pytest.mark.asyncio
async def test_http_geo_spatial_planning_agent_adapter_maps_region_chunk_response(monkeypatch):
    monkeypatch.setattr("src.adapters.ai.shared_agent_http.httpx.AsyncClient", _FakeAsyncClient)
    monkeypatch.setattr(
        "src.adapters.ai.shared_agent_http.id_token.fetch_id_token",
        lambda _request, _audience: "agent-token",
    )
    _FakeAsyncClient.calls = []
    adapter = HttpGeoSpatialPlanningAgentAdapter(
        settings=SimpleNamespace(
            geo_spatial_planning_agent_service_url="https://planning.run.app",
            geo_spatial_planning_agent_audience="https://planning.run.app",
            geo_agent_request_timeout_seconds=30,
            geo_agent_max_retries=1,
        )
    )
    parcel_catalog = [
        SpatialPlanningParcelCatalogEntry(
            parcel_id="parcel-1",
            centroid=Coordinate(longitude=153.1, latitude=-28.0),
            bbox_min=Coordinate(longitude=153.09, latitude=-28.01),
            bbox_max=Coordinate(longitude=153.11, latitude=-27.99),
            approximate_area_m2=800,
            simplified_polygon=[],
            lot_plan="1 RP1",
            address_text="1 Test St",
        )
    ]

    result = await adapter.plan_region_chunks(
        image_bytes=b"image",
        image_mime_type="image/png",
        region_id="region-1",
        region_name="Carrara",
        parcel_catalog=parcel_catalog,
        constraints={"max_chunk_size": 150},
        validation_errors=[],
    )

    assert result.planning_mode == "region_chunk_planning"
    assert result.chunks[0].group_id == "chunk_001"
    assert _FakeAsyncClient.calls[0]["headers"]["Authorization"] == "Bearer agent-token"
    assert _FakeAsyncClient.calls[0]["json"]["payload"]["planning_mode"] == "region_chunk_planning"

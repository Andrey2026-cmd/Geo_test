import pytest

from src.domain.geo import Coordinate, SpatialPlanningParcelCatalogEntry
from src.runtime_agents.geo_spatial_planning_agent.llm_geo_spatial_planning_agent import LLMGeoSpatialPlanningAgent


class _FakeLLMService:
    def __init__(self) -> None:
        self.calls = []

    async def run(self, task, payload, meta=None):
        self.calls.append((task, payload))
        if payload["planning_mode"] == "region_chunk_planning":
            data = {
                "planning_mode": "region_chunk_planning",
                "chunks": [
                    {
                        "chunk_id": "chunk_001",
                        "assigned_parcel_ids": ["parcel-1", "parcel-2"],
                        "reason": "Same residential cluster.",
                    }
                ],
                "unassigned_parcel_ids": [],
                "warnings": [],
            }
        else:
            data = {
                "planning_mode": "chunk_puzzle_planning",
                "fragments": [
                    {
                        "fragment_id": "puzzle_001",
                        "assigned_parcel_ids": ["parcel-1"],
                        "reason": "Small connected group.",
                    }
                ],
                "unassigned_parcel_ids": [],
                "warnings": [],
            }
        return type("Result", (), {"ok": True, "data": data, "error": None})()


def _catalog_entry(parcel_id: str) -> SpatialPlanningParcelCatalogEntry:
    return SpatialPlanningParcelCatalogEntry(
        parcel_id=parcel_id,
        centroid=Coordinate(longitude=153.36, latitude=-28.01),
        bbox_min=Coordinate(longitude=153.35, latitude=-28.02),
        bbox_max=Coordinate(longitude=153.37, latitude=-28.00),
        approximate_area_m2=100.0,
        simplified_polygon=[],
        lot_plan="1RP100001",
        address_text="12 Riverwalk Drive, Carrara",
    )


@pytest.mark.asyncio
async def test_spatial_planning_agent_uses_region_planning_mode() -> None:
    llm_service = _FakeLLMService()
    agent = LLMGeoSpatialPlanningAgent(llm_service=llm_service)

    result = await agent.plan_region_chunks(
        image_bytes=b"img",
        image_mime_type="image/png",
        region_id="LOC123",
        region_name="Carrara",
        parcel_catalog=[_catalog_entry("parcel-1"), _catalog_entry("parcel-2")],
        constraints={"max_parcels_per_group": 300},
    )

    assert result.planning_mode == "region_chunk_planning"
    assert result.chunks[0].assigned_parcel_ids == ["parcel-1", "parcel-2"]
    assert llm_service.calls[0][0] == "geo_spatial_planning_task"
    assert llm_service.calls[0][1]["planning_mode"] == "region_chunk_planning"


@pytest.mark.asyncio
async def test_spatial_planning_agent_uses_chunk_puzzle_mode() -> None:
    llm_service = _FakeLLMService()
    agent = LLMGeoSpatialPlanningAgent(llm_service=llm_service)

    result = await agent.plan_chunk_puzzle_fragments(
        image_bytes=b"img",
        image_mime_type="image/png",
        chunk_id="LOC123-chunk-001",
        region_name="Carrara",
        parcel_catalog=[_catalog_entry("parcel-1")],
        constraints={"max_parcels_per_group": 24},
    )

    assert result.planning_mode == "chunk_puzzle_planning"
    assert result.fragments[0].assigned_parcel_ids == ["parcel-1"]
    assert llm_service.calls[0][1]["planning_mode"] == "chunk_puzzle_planning"
    assert llm_service.calls[0][1]["parcel_catalog"][0]["lot_plan"] == "1RP100001"

from src.llm.tasks.geo_spatial_planning_task import build_provider_request


def test_geo_spatial_planning_task_region_prompt_excludes_scoring_logic() -> None:
    request = build_provider_request(
        {
            "planning_mode": "region_chunk_planning",
            "scope_id": "LOC123",
            "scope_name": "Carrara",
            "parcel_catalog": [{"parcel_id": "parcel-1"}],
            "constraints": {"max_parcels_per_group": 300},
            "image_bytes": b"img",
            "image_mime_type": "image/png",
        },
        None,
    )

    assert "You are geo_spatial_planning_agent" in request.instructions
    assert "divide the whole region into client-facing chunks" in request.instructions
    assert "green_pool" not in request.instructions
    assert "Google Sheets" in request.instructions
    assert "group parcel_id values into logical spatial work zones" in request.instructions


def test_geo_spatial_planning_task_chunk_prompt_excludes_neglected_property_analysis() -> None:
    request = build_provider_request(
        {
            "planning_mode": "chunk_puzzle_planning",
            "scope_id": "LOC123-chunk-001",
            "scope_name": "Carrara",
            "parcel_catalog": [{"parcel_id": "parcel-1"}],
            "constraints": {"max_parcels_per_group": 24},
            "image_bytes": b"img",
            "image_mime_type": "image/png",
        },
        None,
    )

    assert "divide the selected chunk into Stage 1 puzzle fragments" in request.instructions
    assert "green_pool" not in request.instructions
    assert "Google Drive" in request.instructions
    assert "return only the structured JSON contract requested by backend" in request.instructions

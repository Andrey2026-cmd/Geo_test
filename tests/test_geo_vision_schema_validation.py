from src.llm.vertex.vertex_schema_builder import build_geo_vision_response_schema
from src.llm.vertex.vertex_schema_validator import validate_against_schema


def test_geo_vision_schema_rejects_empty_finding_objects() -> None:
    payload = {
        "fragment_id": "frag-1",
        "analysis_status": "completed",
        "parcels": [
            {
                "parcel_id": "parcel-1",
                "findings": [{}, {}],
                "parcel_summary": "Likely issue",
                "analysis_confidence": 0.81,
            }
        ],
    }

    ok, reason = validate_against_schema(payload, build_geo_vision_response_schema())

    assert ok is False
    assert reason is not None
    assert "feature_key" in reason

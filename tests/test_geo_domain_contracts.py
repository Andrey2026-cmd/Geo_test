import pytest
from pydantic import ValidationError

from src.domain.geo import CadastralParcel, Coordinate, MapFragment, ParcelGeometry, RegionBoundary
from src.domain.imagery import ImageZone, VisionFeature, VisionFinding
from src.domain.jobs import ResultRow
from src.domain.scoring import ScoringConfig, ScoringRule


def _coordinate(longitude: float = 153.36, latitude: float = -28.02) -> Coordinate:
    return Coordinate(longitude=longitude, latitude=latitude)


def test_parcel_and_fragment_models_are_strict() -> None:
    geometry = ParcelGeometry(
        geometry_type="polygon",
        rings=[[_coordinate(), _coordinate(153.37, -28.02), _coordinate(153.37, -28.03)]],
        centroid=_coordinate(),
        source_crs="EPSG:4326",
    )

    parcel = CadastralParcel(
        parcel_id="parcel-1",
        lot_plan="1/SP123",
        address_text="1 Example Street, Carrara",
        region_id="carrara",
        geometry=geometry,
        source="qld_arcgis",
    )
    fragment = MapFragment(
        fragment_id="fragment-1",
        region_id="carrara",
        parcel_ids=[parcel.parcel_id],
        analysis_parcel_ids=[parcel.parcel_id],
        deferred_parcel_ids=[],
        bbox_min=_coordinate(153.35, -28.04),
        bbox_max=_coordinate(153.38, -28.01),
        target_width_px=1600,
        target_height_px=1600,
    )

    assert fragment.parcel_ids == ["parcel-1"]
    assert fragment.analysis_parcel_ids == ["parcel-1"]

    with pytest.raises(ValidationError):
        RegionBoundary(
            geometry_type="polygon",
            rings=[[_coordinate(), _coordinate(153.37, -28.02), _coordinate(153.37, -28.03)]],
            source_crs="EPSG:4326",
            unexpected=True,
        )


def test_vision_finding_is_parcel_level() -> None:
    finding = VisionFinding(
        parcel_id="parcel-1",
        feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
        confidence=0.82,
        evidence_description="Pool appears green and unmanaged",
        image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=120, height=90),
        is_ambiguous=False,
    )

    assert finding.parcel_id == "parcel-1"


def test_scoring_config_and_result_row_are_strict() -> None:
    config = ScoringConfig(
        rules=[ScoringRule(feature_key="green_pool", weight=30, minimum_confidence=0.7)],
        high_priority_threshold=60,
        medium_priority_threshold=30,
    )

    row = ResultRow(
        job_id="job-1",
        region_name="Carrara",
        parcel_id="parcel-1",
        address_text="1 Example Street, Carrara",
        coordinates="-28.02,153.36",
        found_features="green_pool",
        confidence=0.82,
        score=30,
        status="medium_priority",
        review_stage="stage1_screening",
        candidate_decision="candidate",
        candidate_reason="Stage 1 candidate triggered by: green_pool",
        reason="Green pool detected",
    )

    assert config.rules[0].feature_key == "green_pool"
    assert row.parcel_id == "parcel-1"

from src.domain.geo import CadastralParcel, Coordinate, ParcelGeometry
from src.domain.imagery import ImageZone, VisionFeature, VisionFinding
from src.domain.scoring import ScoringResult
from src.use_cases.result_export import build_result_rows


def _parcel(parcel_id: str, *, lot_plan: str = "1RP100001", address_text: str = "12 Riverwalk Drive, Merrimac") -> CadastralParcel:
    return CadastralParcel(
        parcel_id=parcel_id,
        lot_plan=lot_plan,
        address_text=address_text,
        region_id="LOC123",
        geometry=ParcelGeometry(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=153.36, latitude=-28.01),
                Coordinate(longitude=153.361, latitude=-28.01),
                Coordinate(longitude=153.361, latitude=-28.011),
            ]],
            centroid=Coordinate(longitude=153.3605, latitude=-28.0105),
            source_crs="EPSG:4326",
        ),
        source="test",
    )


def test_build_result_rows_creates_one_row_per_scored_parcel():
    findings = [
        VisionFinding(
            parcel_id="parcel-1",
            feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
            confidence=0.82,
            evidence_description="Pool appears green.",
            image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
        )
    ]
    scoring_results = [
        ScoringResult(
            parcel_id="parcel-1",
            score=30,
            status="medium_priority",
            confidence=0.82,
            applied_feature_keys=["green_pool"],
            explanation="green_pool",
            review_stage="stage1_screening",
            screening_decision="candidate",
            screening_reason="Stage 1 candidate triggered by: green_pool",
        )
    ]

    rows = build_result_rows(
        job_id="job-1",
        region_name="Merrimac",
        analysis_parcel_ids=["parcel-1"],
        parcels=[_parcel("parcel-1")],
        source_image_link="https://drive.google.com/source",
        findings=findings,
        scoring_results=scoring_results,
        export_language="en",
    )

    assert len(rows) == 1
    assert rows[0].parcel_id == "parcel-1"
    assert rows[0].address_text == "12 Riverwalk Drive, Merrimac"
    assert rows[0].found_features == "Green pool"
    assert rows[0].status == "medium_priority"
    assert rows[0].review_stage == "stage1_screening"
    assert rows[0].candidate_decision == "candidate"
    assert rows[0].candidate_reason == "Stage 1 candidate triggered by: green_pool"
    assert rows[0].reason == "Green pool"
    assert rows[0].source_image_link == "https://drive.google.com/source"


def test_build_result_rows_keeps_no_action_rows_for_analyzed_parcels():
    scoring_results = [
        ScoringResult(
            parcel_id="parcel-1",
            score=0,
            status="no_action",
            confidence=0.0,
            applied_feature_keys=[],
            explanation="No qualifying findings",
            review_stage="stage1_screening",
            screening_decision="screened_out",
            screening_reason="Stage 1 screening found no qualifying neglect signals",
        )
    ]

    rows = build_result_rows(
        job_id="job-1",
        region_name="Merrimac",
        analysis_parcel_ids=["parcel-1"],
        parcels=[_parcel("parcel-1", address_text="Lot/Plan 1RP100001, Merrimac")],
        source_image_link="https://drive.google.com/source",
        findings=[],
        scoring_results=scoring_results,
        export_language="ru",
    )

    assert len(rows) == 1
    assert rows[0].parcel_id == "parcel-1"
    assert rows[0].score == 0
    assert rows[0].status == "признаки не обнаружены"
    assert rows[0].review_stage == "этап 1: первичный отбор"
    assert rows[0].candidate_decision == "отсеян на этапе 1"
    assert rows[0].candidate_reason == "На этапе 1 участок не отобран: подтвержденные сигналы проблемности не обнаружены"
    assert rows[0].reason == "Подтвержденные признаки не обнаружены"
    assert rows[0].coordinates == "n/a"


def test_build_result_rows_localizes_customer_facing_values_to_russian():
    findings = [
        VisionFinding(
            parcel_id="parcel-1",
            feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
            confidence=0.82,
            evidence_description="Pool appears green.",
            image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
        )
    ]
    scoring_results = [
        ScoringResult(
            parcel_id="parcel-1",
            score=30,
            status="medium_priority",
            confidence=0.82,
            applied_feature_keys=["green_pool"],
            explanation="green_pool",
            review_stage="stage1_screening",
            screening_decision="candidate",
            screening_reason="Stage 1 candidate triggered by: green_pool",
        )
    ]

    rows = build_result_rows(
        job_id="job-1",
        region_name="Merrimac",
        analysis_parcel_ids=["parcel-1"],
        parcels=[_parcel("parcel-1")],
        source_image_link="https://drive.google.com/source",
        findings=findings,
        scoring_results=scoring_results,
        export_language="ru",
    )

    assert rows[0].found_features == "зеленый бассейн"
    assert rows[0].status == "средний приоритет"
    assert rows[0].review_stage == "этап 1: первичный отбор"
    assert rows[0].candidate_decision == "кандидат"
    assert rows[0].candidate_reason == "Участок отобран на этапе 1 по признакам: green_pool"
    assert rows[0].reason == "Обнаружены признаки: зеленый бассейн"

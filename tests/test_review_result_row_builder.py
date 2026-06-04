from src.domain.geo import CadastralParcel, Coordinate, MapFragment, ParcelGeometry
from src.domain.imagery import ImageZone, VisionFeature, VisionFinding
from src.domain.scoring import ScoringResult, Stage2ReviewResult
from src.use_cases.result_export import build_chunk_review_rows, build_fragment_review_row, build_parcel_review_row


def _parcel(parcel_id: str, address_text: str) -> CadastralParcel:
    return CadastralParcel(
        parcel_id=parcel_id,
        lot_plan="1RP100001",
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


def _fragment() -> MapFragment:
    return MapFragment(
        fragment_id="fragment-1",
        region_id="LOC123",
        parcel_ids=["parcel-1", "parcel-2"],
        analysis_parcel_ids=["parcel-1", "parcel-2"],
        deferred_parcel_ids=[],
        bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
        bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
        target_width_px=1800,
        target_height_px=1200,
    )


def test_chunk_review_row_builder_joins_addresses_with_newlines():
    fragment = _fragment()
    rows = build_chunk_review_rows(
        processed_at="2026-05-20T10:00:00+00:00",
        job_id="job-1",
        region_name="Carrara",
        chunk_id="chunk-1",
        chunk_index=1,
        fragments=[fragment],
        parcels=[
            _parcel("parcel-1", "12 Riverwalk Drive, Carrara"),
            _parcel("parcel-2", "14 Riverwalk Drive, Carrara"),
        ],
        findings_by_fragment_id={
            "fragment-1": [
                VisionFinding(
                    parcel_id="parcel-1",
                    feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
                    confidence=0.82,
                    evidence_description="Pool appears green.",
                    image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
                )
            ]
        },
        scores_by_fragment_id={
            "fragment-1": [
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
        },
        source_image_links_by_fragment_id={"fragment-1": "https://drive/source"},
        annotated_image_links_by_fragment_id={"fragment-1": "https://drive/annotated"},
    )

    assert rows[0].cadastral_addresses == "12 Riverwalk Drive, Carrara\n14 Riverwalk Drive, Carrara"
    assert rows[0].parcel_ids == "parcel-1\nparcel-2"
    assert rows[0].candidate_addresses == "12 Riverwalk Drive, Carrara"


def test_fragment_review_row_builder_separates_all_and_affected_addresses():
    fragment = _fragment()
    row = build_fragment_review_row(
        processed_at="2026-05-20T10:00:00+00:00",
        job_id="job-1",
        region_name="Carrara",
        chunk_id="1",
        chunk_index=1,
        fragment_index=1,
        fragment=fragment,
        parcels=[
            _parcel("parcel-1", "12 Riverwalk Drive, Carrara"),
            _parcel("parcel-2", "14 Riverwalk Drive, Carrara"),
        ],
        findings=[
            VisionFinding(
                parcel_id="parcel-1",
                feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
                confidence=0.82,
                evidence_description="Pool appears green.",
                image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
            )
        ],
        scoring_results=[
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
            ),
            ScoringResult(
                parcel_id="parcel-2",
                score=0,
                status="no_action",
                confidence=0.0,
                applied_feature_keys=[],
                explanation="No qualifying findings",
                review_stage="stage1_screening",
                screening_decision="screened_out",
                screening_reason="Stage 1 screening found no qualifying neglect signals",
            ),
        ],
        review_results=[
            Stage2ReviewResult(
                parcel_id="parcel-1",
                stage1_candidate_signals=["green_pool"],
                stage2_final_signals=["green_pool"],
                ai_certainty_decision="probable_sign",
                decision_reason="Stage 2 found likely signals for this parcel: green_pool.",
                uncertainty_comment="AI sees likely evidence.",
                confidence=0.82,
            )
        ],
        source_image_link="https://drive/chunk",
        detailed_review_image_link="https://drive/detail",
        annotated_image_link="https://drive/annotated",
        export_language="en",
    )

    assert row.cadastral_addresses == "12 Riverwalk Drive, Carrara\n14 Riverwalk Drive, Carrara"
    assert row.affected_addresses == "12 Riverwalk Drive, Carrara"
    assert row.affected_parcel_ids == "parcel-1"


def test_parcel_review_row_builder_includes_address_coordinates_score_and_certainty():
    parcel = _parcel("parcel-1", "12 Riverwalk Drive, Carrara")
    row = build_parcel_review_row(
        processed_at="2026-05-20T10:00:00+00:00",
        job_id="job-1",
        region_name="Carrara",
        chunk_id="1",
        fragment_id="fragment-1",
        parcel=parcel,
        scoring_result=ScoringResult(
            parcel_id="parcel-1",
            score=30,
            status="medium_priority",
            confidence=0.82,
            applied_feature_keys=["green_pool"],
            explanation="green_pool",
            review_stage="stage1_screening",
            screening_decision="candidate",
            screening_reason="Stage 1 candidate triggered by: green_pool",
        ),
        review_result=Stage2ReviewResult(
            parcel_id="parcel-1",
            stage1_candidate_signals=["green_pool"],
            stage2_final_signals=["green_pool"],
            ai_certainty_decision="probable_sign",
            decision_reason="Stage 2 found likely signals for this parcel: green_pool.",
            uncertainty_comment="AI sees likely evidence.",
            confidence=0.82,
        ),
        parcel_findings=[
            VisionFinding(
                parcel_id="parcel-1",
                feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
                confidence=0.82,
                evidence_description="Pool appears green.",
                image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
            )
        ],
        source_image_link="https://drive/chunk",
        detailed_review_image_link="https://drive/detail",
        annotated_image_link="https://drive/annotated",
        export_language="en",
    )

    assert row.address_text == "12 Riverwalk Drive, Carrara"
    assert row.coordinates == "-28.010500,153.360500"
    assert row.ai_score == 30
    assert row.ai_confidence == 0.82
    assert row.ai_certainty == "probable sign"

from src.domain.imagery import ImageZone, VisionFeature, VisionFinding
from src.domain.scoring import ScoringConfig, ScoringRule
from src.use_cases.scoring import evaluate_stage2_review


def test_evaluate_stage2_review_returns_clear_sign_for_high_confidence_non_ambiguous_findings():
    result = evaluate_stage2_review(
        parcel_id="parcel-1",
        stage1_candidate_signals=["green_pool"],
        findings=[
            VisionFinding(
                parcel_id="parcel-1",
                feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
                confidence=0.9,
                evidence_description="Pool appears green and unmanaged.",
                image_zone=ImageZone(zone_type="bbox", x=1, y=2, width=3, height=4),
            )
        ],
        config=ScoringConfig(
            rules=[ScoringRule(feature_key="green_pool", weight=30, minimum_confidence=0.7)],
            high_priority_threshold=50,
            medium_priority_threshold=20,
        ),
    )

    assert result.ai_certainty_decision == "clear_sign"
    assert result.stage2_final_signals == ["green_pool"]

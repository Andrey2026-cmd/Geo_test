from src.domain.imagery import ImageZone, VisionFeature, VisionFinding
from src.domain.scoring import ScoringConfig, ScoringRule
from src.use_cases.scoring import score_parcel_findings


def test_score_parcel_findings_applies_thresholds_and_confidence():
    config = ScoringConfig(
        rules=[
            ScoringRule(feature_key="green_pool", weight=30, minimum_confidence=0.7),
            ScoringRule(feature_key="junk", weight=20, minimum_confidence=0.6),
        ],
        high_priority_threshold=40,
        medium_priority_threshold=20,
    )
    findings = [
        VisionFinding(
            parcel_id="parcel-1",
            feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
            confidence=0.82,
            evidence_description="Pool appears green.",
            image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
        ),
        VisionFinding(
            parcel_id="parcel-1",
            feature=VisionFeature(feature_key="junk", feature_label="Junk", category="clutter"),
            confidence=0.72,
            evidence_description="Visible stored clutter.",
            image_zone=ImageZone(zone_type="bbox", x=12, y=21, width=20, height=22),
        ),
    ]

    result = score_parcel_findings(parcel_id="parcel-1", findings=findings, config=config)

    assert result.parcel_id == "parcel-1"
    assert result.score == 50
    assert result.status == "high_priority"
    assert result.confidence == (0.82 + 0.72) / 2
    assert result.applied_feature_keys == ["green_pool", "junk"]
    assert result.review_stage == "stage1_screening"
    assert result.screening_decision == "candidate"
    assert result.screening_reason == "Stage 1 candidate triggered by: green_pool, junk"


def test_score_parcel_findings_ignores_below_threshold():
    config = ScoringConfig(
        rules=[ScoringRule(feature_key="green_pool", weight=30, minimum_confidence=0.9)],
        high_priority_threshold=50,
        medium_priority_threshold=20,
    )
    findings = [
        VisionFinding(
            parcel_id="parcel-1",
            feature=VisionFeature(feature_key="green_pool", feature_label="Green pool", category="pool"),
            confidence=0.82,
            evidence_description="Pool appears green.",
            image_zone=ImageZone(zone_type="bbox", x=10, y=20, width=30, height=40),
        )
    ]

    result = score_parcel_findings(parcel_id="parcel-1", findings=findings, config=config)

    assert result.score == 0
    assert result.status == "no_action"
    assert result.applied_feature_keys == []
    assert result.review_stage == "stage1_screening"
    assert result.screening_decision == "screened_out"
    assert result.screening_reason == "Stage 1 screening found no qualifying neglect signals"

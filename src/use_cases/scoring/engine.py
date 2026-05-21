"""Backend-owned parcel scoring engine."""
from __future__ import annotations

from src.domain.imagery import VisionFinding
from src.domain.scoring import ScoringConfig, ScoringResult


def score_parcel_findings(*, parcel_id: str, findings: list[VisionFinding], config: ScoringConfig) -> ScoringResult:
    """Score one parcel from validated findings using backend-owned rules."""
    rules_by_key = {rule.feature_key: rule for rule in config.rules if rule.enabled}
    score = 0
    applied_feature_keys: list[str] = []
    confidences: list[float] = []

    for finding in findings:
        rule = rules_by_key.get(finding.feature.feature_key)
        if rule is None or finding.confidence < rule.minimum_confidence:
            continue
        score += rule.weight
        applied_feature_keys.append(finding.feature.feature_key)
        confidences.append(finding.confidence)

    if score >= config.high_priority_threshold:
        status = "high_priority"
    elif score >= config.medium_priority_threshold:
        status = "medium_priority"
    elif score > 0:
        status = "low_priority"
    else:
        status = "no_action"

    confidence = sum(confidences) / len(confidences) if confidences else 0.0
    explanation = ", ".join(applied_feature_keys) if applied_feature_keys else "No qualifying findings"
    screening_decision = "candidate" if applied_feature_keys else "screened_out"
    screening_reason = (
        f"Stage 1 candidate triggered by: {', '.join(applied_feature_keys)}"
        if applied_feature_keys
        else "Stage 1 screening found no qualifying neglect signals"
    )
    return ScoringResult(
        parcel_id=parcel_id,
        score=score,
        status=status,
        confidence=confidence,
        applied_feature_keys=applied_feature_keys,
        explanation=explanation,
        review_stage="stage1_screening",
        screening_decision=screening_decision,
        screening_reason=screening_reason,
    )

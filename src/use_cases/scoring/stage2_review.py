"""Stage 2 detailed review evaluation for shortlisted parcels."""
from __future__ import annotations

from src.domain.imagery import VisionFinding
from src.domain.scoring import ScoringConfig, Stage2ReviewResult


def evaluate_stage2_review(
    *,
    parcel_id: str,
    stage1_candidate_signals: list[str],
    findings: list[VisionFinding],
    config: ScoringConfig,
) -> Stage2ReviewResult:
    """Evaluate final AI certainty for one shortlisted parcel."""
    rules_by_key = {rule.feature_key: rule for rule in config.rules if rule.enabled}
    qualifying_findings = [
        finding
        for finding in findings
        if (rule := rules_by_key.get(finding.feature.feature_key)) is not None
        and finding.confidence >= rule.minimum_confidence
    ]
    stage2_signals = [finding.feature.feature_key for finding in qualifying_findings]
    confidence = max((finding.confidence for finding in qualifying_findings), default=0.0)
    ambiguity_reasons = [str(finding.ambiguity_reason or "").strip() for finding in qualifying_findings if finding.is_ambiguous]
    ambiguity_reasons = [reason for reason in ambiguity_reasons if reason]

    if not qualifying_findings:
        return Stage2ReviewResult(
            parcel_id=parcel_id,
            stage1_candidate_signals=stage1_candidate_signals,
            stage2_final_signals=[],
            ai_certainty_decision="human_review",
            decision_reason="Stage 2 did not confirm a clear qualifying signal for this parcel.",
            uncertainty_comment="Human review is required because Stage 1 shortlisted the parcel but Stage 2 did not confirm a clear signal.",
            confidence=0.0,
        )

    if ambiguity_reasons:
        return Stage2ReviewResult(
            parcel_id=parcel_id,
            stage1_candidate_signals=stage1_candidate_signals,
            stage2_final_signals=stage2_signals,
            ai_certainty_decision="human_review",
            decision_reason=f"Stage 2 found potentially relevant signals but ambiguity remains: {', '.join(stage2_signals)}.",
            uncertainty_comment="; ".join(ambiguity_reasons),
            confidence=confidence,
        )

    if confidence >= 0.85:
        return Stage2ReviewResult(
            parcel_id=parcel_id,
            stage1_candidate_signals=stage1_candidate_signals,
            stage2_final_signals=stage2_signals,
            ai_certainty_decision="clear_sign",
            decision_reason=f"Stage 2 clearly confirmed these signals: {', '.join(stage2_signals)}.",
            uncertainty_comment="No major ambiguity detected by AI during detailed review.",
            confidence=confidence,
        )

    return Stage2ReviewResult(
        parcel_id=parcel_id,
        stage1_candidate_signals=stage1_candidate_signals,
        stage2_final_signals=stage2_signals,
        ai_certainty_decision="probable_sign",
        decision_reason=f"Stage 2 found likely signals for this parcel: {', '.join(stage2_signals)}.",
        uncertainty_comment="AI sees likely evidence, but certainty is not high enough to mark the signal as fully clear.",
        confidence=confidence,
    )

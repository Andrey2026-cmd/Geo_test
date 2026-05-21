"""Builders for review-mode-specific Google Sheets rows."""
from __future__ import annotations

from collections import defaultdict

from src.domain.geo import CadastralParcel, MapFragment
from src.domain.imagery import VisionFinding
from src.domain.jobs import ChunkReviewRow, FragmentReviewRow, ParcelReviewRow
from src.domain.scoring import ScoringResult, Stage2ReviewResult


def build_chunk_review_rows(
    *,
    processed_at: str,
    job_id: str,
    region_name: str,
    chunk_id: str,
    chunk_index: int | None,
    fragments: list[MapFragment],
    parcels: list[CadastralParcel],
    findings_by_fragment_id: dict[str, list[VisionFinding]],
    scores_by_fragment_id: dict[str, list[ScoringResult]],
    source_image_links_by_fragment_id: dict[str, str],
    annotated_image_links_by_fragment_id: dict[str, str],
    map_link: str | None = None,
    error_message_by_fragment_id: dict[str, str] | None = None,
) -> list[ChunkReviewRow]:
    """Build one customer-facing row per processed fragment in whole-chunk mode."""
    parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
    errors = error_message_by_fragment_id or {}
    rows: list[ChunkReviewRow] = []
    for fragment_index, fragment in enumerate(fragments, start=1):
        fragment_parcels = [parcels_by_id[parcel_id] for parcel_id in fragment.analysis_parcel_ids if parcel_id in parcels_by_id]
        fragment_findings = findings_by_fragment_id.get(fragment.fragment_id, [])
        fragment_scores = scores_by_fragment_id.get(fragment.fragment_id, [])
        candidate_scores = [score for score in fragment_scores if score.screening_decision == "candidate"]
        feature_keys = _unique_feature_keys(fragment_findings)
        candidate_parcel_ids = [score.parcel_id for score in candidate_scores]
        rows.append(
            ChunkReviewRow(
                processed_at=processed_at,
                job_id=job_id,
                region_name=region_name,
                review_mode="whole_chunk",
                chunk_id=chunk_id,
                fragment_id=fragment.fragment_id,
                fragment_label=_build_fragment_label(chunk_index=chunk_index, fragment_index=fragment_index),
                parcel_count=len(fragment_parcels),
                cadastral_addresses=_join_lines(_parcel_address(parcel) for parcel in fragment_parcels),
                parcel_ids=_join_lines(parcel.parcel_id for parcel in fragment_parcels),
                ai_summary=_build_chunk_ai_summary(
                    feature_keys=feature_keys,
                    candidate_count=len(candidate_scores),
                    parcel_count=len(fragment_parcels),
                ),
                found_features=", ".join(feature_keys),
                candidate_parcel_count=len(candidate_scores),
                candidate_addresses=_join_lines(
                    _parcel_address(parcels_by_id[parcel_id])
                    for parcel_id in candidate_parcel_ids
                    if parcel_id in parcels_by_id
                ),
                high_priority_count=sum(1 for score in fragment_scores if score.status == "high_priority"),
                medium_priority_count=sum(1 for score in fragment_scores if score.status == "medium_priority"),
                max_ai_score=max((score.score for score in fragment_scores), default=0),
                avg_ai_confidence=_average(score.confidence for score in fragment_scores if score.confidence > 0),
                map_link=map_link,
                source_image_link=source_image_links_by_fragment_id.get(fragment.fragment_id),
                annotated_image_link=annotated_image_links_by_fragment_id.get(fragment.fragment_id),
                status="failed" if errors.get(fragment.fragment_id) else "completed",
                error_message=errors.get(fragment.fragment_id, ""),
                idempotency_key=f"{job_id}|whole_chunk|{chunk_id}|{fragment.fragment_id}",
            )
        )
    return rows


def build_fragment_review_row(
    *,
    processed_at: str,
    job_id: str,
    region_name: str,
    chunk_id: str,
    chunk_index: int | None,
    fragment_index: int | None,
    fragment: MapFragment,
    parcels: list[CadastralParcel],
    findings: list[VisionFinding],
    scoring_results: list[ScoringResult],
    review_results: list[Stage2ReviewResult],
    source_image_link: str | None,
    detailed_review_image_link: str | None,
    annotated_image_link: str | None,
    map_link: str | None = None,
    status: str = "completed",
    error_message: str = "",
) -> FragmentReviewRow:
    """Build one customer-facing row for a selected AI fragment review."""
    parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
    feature_keys = _unique_feature_keys(findings)
    affected_scores = [score for score in scoring_results if score.score > 0]
    affected_parcel_ids = [score.parcel_id for score in affected_scores]
    confidence = max((result.confidence for result in review_results), default=0.0)
    certainty = _max_certainty((result.ai_certainty_decision for result in review_results))
    decision_reason = _combine_unique_text(result.decision_reason for result in review_results)
    uncertainty_comment = _combine_unique_text(result.uncertainty_comment for result in review_results)
    return FragmentReviewRow(
        processed_at=processed_at,
        job_id=job_id,
        region_name=region_name,
        review_mode="ai_fragment",
        chunk_id=chunk_id,
        fragment_id=fragment.fragment_id,
        fragment_label=_build_fragment_label(chunk_index=chunk_index, fragment_index=fragment_index),
        parcel_count=len(fragment.analysis_parcel_ids),
        cadastral_addresses=_join_lines(
            _parcel_address(parcels_by_id[parcel_id])
            for parcel_id in fragment.analysis_parcel_ids
            if parcel_id in parcels_by_id
        ),
        parcel_ids=_join_lines(fragment.analysis_parcel_ids),
        target_area_description=f"Selected AI fragment {fragment_index or 1} inside chunk {chunk_index or chunk_id}.",
        ai_summary=_build_fragment_ai_summary(feature_keys=feature_keys, affected_count=len(affected_parcel_ids)),
        found_features=", ".join(feature_keys),
        affected_parcel_ids=_join_lines(affected_parcel_ids),
        affected_addresses=_join_lines(
            _parcel_address(parcels_by_id[parcel_id])
            for parcel_id in affected_parcel_ids
            if parcel_id in parcels_by_id
        ),
        ai_score=max((score.score for score in scoring_results), default=0),
        ai_confidence=confidence,
        ai_certainty=certainty,
        decision_reason=decision_reason or "Detailed fragment review completed.",
        uncertainty_comment=uncertainty_comment,
        map_link=map_link,
        source_image_link=source_image_link,
        detailed_review_image_link=detailed_review_image_link,
        annotated_image_link=annotated_image_link,
        status=status,
        error_message=error_message,
        idempotency_key=f"{job_id}|ai_fragment|{chunk_id}|{fragment.fragment_id}",
    )


def build_parcel_review_row(
    *,
    processed_at: str,
    job_id: str,
    region_name: str,
    chunk_id: str,
    fragment_id: str,
    parcel: CadastralParcel,
    scoring_result: ScoringResult,
    review_result: Stage2ReviewResult,
    source_image_link: str | None,
    detailed_review_image_link: str | None,
    annotated_image_link: str | None,
    map_link: str | None = None,
    status: str = "completed",
    error_message: str = "",
) -> ParcelReviewRow:
    """Build one customer-facing row for a selected cadastral parcel review."""
    return ParcelReviewRow(
        processed_at=processed_at,
        job_id=job_id,
        region_name=region_name,
        review_mode="cadastral_parcel",
        chunk_id=chunk_id,
        fragment_id=fragment_id,
        parcel_id=parcel.parcel_id,
        address_text=_parcel_address(parcel),
        coordinates=_coordinates(parcel),
        ai_score=scoring_result.score,
        ai_confidence=review_result.confidence,
        ai_certainty=review_result.ai_certainty_decision,
        final_status=_final_status_label(scoring_result.status),
        found_features=", ".join(scoring_result.applied_feature_keys),
        decision_reason=review_result.decision_reason,
        uncertainty_comment=review_result.uncertainty_comment,
        map_link=map_link,
        source_image_link=source_image_link,
        detailed_review_image_link=detailed_review_image_link,
        annotated_image_link=annotated_image_link,
        status=status,
        error_message=error_message,
        idempotency_key=f"{job_id}|cadastral_parcel|{parcel.parcel_id}",
    )


def group_findings_by_fragment_id(
    fragment_findings: list[tuple[str, list[VisionFinding]]],
) -> dict[str, list[VisionFinding]]:
    """Normalize collected fragment findings into a lookup."""
    grouped: dict[str, list[VisionFinding]] = defaultdict(list)
    for fragment_id, findings in fragment_findings:
        grouped[fragment_id].extend(findings)
    return dict(grouped)


def _build_fragment_label(*, chunk_index: int | None, fragment_index: int | None) -> str:
    if chunk_index is not None and fragment_index is not None:
        return f"Chunk {chunk_index} / Fragment {fragment_index}"
    if fragment_index is not None:
        return f"Fragment {fragment_index}"
    if chunk_index is not None:
        return f"Chunk {chunk_index}"
    return "Fragment review"


def _build_chunk_ai_summary(*, feature_keys: list[str], candidate_count: int, parcel_count: int) -> str:
    if not feature_keys:
        return f"AI found no qualifying neglect signals across {parcel_count} parcels in this fragment."
    return (
        f"AI found {', '.join(feature_keys)} across this fragment. "
        f"{candidate_count} parcel(s) were shortlisted for follow-up review."
    )


def _build_fragment_ai_summary(*, feature_keys: list[str], affected_count: int) -> str:
    if not feature_keys:
        return "Detailed fragment review found no qualifying neglect signals."
    return f"Detailed fragment review found {', '.join(feature_keys)} affecting {affected_count} parcel(s)."


def _unique_feature_keys(findings: list[VisionFinding]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for finding in findings:
        feature_key = str(finding.feature.feature_key or "").strip()
        if not feature_key or feature_key in seen:
            continue
        seen.add(feature_key)
        ordered.append(feature_key)
    return ordered


def _average(values: list[float] | tuple[float, ...] | object) -> float:
    normalized = [float(value) for value in values]
    if not normalized:
        return 0.0
    return sum(normalized) / len(normalized)


def _join_lines(values) -> str:
    normalized = [str(value).strip() for value in values if str(value).strip()]
    return "\n".join(normalized)


def _parcel_address(parcel: CadastralParcel) -> str:
    address_text = str(parcel.address_text or "").strip()
    if address_text:
        return address_text
    lot_plan = str(parcel.lot_plan or "").strip()
    if lot_plan:
        return f"Lot/Plan {lot_plan}"
    return parcel.parcel_id


def _coordinates(parcel: CadastralParcel) -> str:
    centroid = parcel.geometry.centroid
    return f"{centroid.latitude:.6f},{centroid.longitude:.6f}"


def _combine_unique_text(values) -> str:
    normalized: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        normalized.append(text)
    return " | ".join(normalized)


def _max_certainty(values) -> str:
    priority = {"clear_sign": 3, "probable_sign": 2, "human_review": 1}
    best = "human_review"
    best_score = 0
    for value in values:
        score = priority.get(str(value or ""), 0)
        if score > best_score:
            best = str(value)
            best_score = score
    return best


def _final_status_label(status: str) -> str:
    return {
        "high_priority": "high priority",
        "medium_priority": "medium priority / human review",
        "low_priority": "low priority",
        "no_action": "low priority",
    }.get(status, status)

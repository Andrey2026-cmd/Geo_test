"""Builders for review-mode-specific Google Sheets rows."""
from __future__ import annotations

from collections import defaultdict

from src.domain.geo import CadastralParcel, MapFragment
from src.domain.imagery import VisionFinding
from src.domain.jobs import ChunkReviewRow, FragmentReviewRow, ParcelReviewRow, SelectedChunkLotPlanRow
from src.domain.scoring import ScoringResult, Stage2ReviewResult
from src.use_cases.result_export.localization import (
    localize_found_features,
    localize_reason,
    localize_status,
    normalize_export_language,
)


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
    export_language: str = "ru",
) -> list[ChunkReviewRow]:
    """Build one customer-facing row per processed fragment in whole-chunk mode."""
    language = normalize_export_language(export_language)
    parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
    errors = error_message_by_fragment_id or {}
    rows: list[ChunkReviewRow] = []
    for fragment_index, fragment in enumerate(fragments, start=1):
        fragment_parcels = [parcels_by_id[parcel_id] for parcel_id in fragment.analysis_parcel_ids if parcel_id in parcels_by_id]
        fragment_findings = findings_by_fragment_id.get(fragment.fragment_id, [])
        fragment_scores = scores_by_fragment_id.get(fragment.fragment_id, [])
        candidate_scores = [score for score in fragment_scores if score.screening_decision == "candidate"]
        feature_summary = _localize_feature_summary(fragment_scores=fragment_scores, findings=fragment_findings, language=language)
        candidate_parcel_ids = [score.parcel_id for score in candidate_scores]
        rows.append(
            ChunkReviewRow(
                processed_at=processed_at,
                job_id=job_id,
                region_name=region_name,
                review_mode=_localize_review_mode("whole_chunk", language=language),
                chunk_id=chunk_id,
                fragment_id=fragment.fragment_id,
                fragment_label=_build_fragment_label(chunk_index=chunk_index, fragment_index=fragment_index, language=language),
                parcel_count=len(fragment_parcels),
                cadastral_addresses=_join_lines(_parcel_address(parcel, language=language) for parcel in fragment_parcels),
                parcel_ids=_join_lines(parcel.parcel_id for parcel in fragment_parcels),
                ai_summary=_build_chunk_ai_summary(
                    feature_summary=feature_summary,
                    candidate_count=len(candidate_scores),
                    parcel_count=len(fragment_parcels),
                    language=language,
                ),
                found_features=feature_summary,
                candidate_parcel_count=len(candidate_scores),
                candidate_addresses=_join_lines(
                    _parcel_address(parcels_by_id[parcel_id], language=language)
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
                status=_localize_row_status(errors.get(fragment.fragment_id), language=language),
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
    export_language: str = "ru",
) -> FragmentReviewRow:
    """Build one customer-facing row for a selected AI fragment review."""
    language = normalize_export_language(export_language)
    parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
    feature_summary = _localize_feature_summary(fragment_scores=scoring_results, findings=findings, language=language)
    affected_scores = [score for score in scoring_results if score.score > 0]
    affected_parcel_ids = [score.parcel_id for score in affected_scores]
    confidence = max((result.confidence for result in review_results), default=0.0)
    certainty = _localize_ai_certainty(_max_certainty((result.ai_certainty_decision for result in review_results)), language=language)
    decision_reason = _combine_unique_text(_localize_stage2_text(result.decision_reason, language=language) for result in review_results)
    uncertainty_comment = _combine_unique_text(_localize_stage2_text(result.uncertainty_comment, language=language) for result in review_results)
    return FragmentReviewRow(
        processed_at=processed_at,
        job_id=job_id,
        region_name=region_name,
        review_mode=_localize_review_mode("ai_fragment", language=language),
        chunk_id=chunk_id,
        fragment_id=fragment.fragment_id,
        fragment_label=_build_fragment_label(chunk_index=chunk_index, fragment_index=fragment_index, language=language),
        parcel_count=len(fragment.analysis_parcel_ids),
        cadastral_addresses=_join_lines(
            _parcel_address(parcels_by_id[parcel_id], language=language)
            for parcel_id in fragment.analysis_parcel_ids
            if parcel_id in parcels_by_id
        ),
        parcel_ids=_join_lines(fragment.analysis_parcel_ids),
        target_area_description=_build_target_area_description(
            chunk_index=chunk_index,
            chunk_id=chunk_id,
            fragment_index=fragment_index,
            language=language,
        ),
        ai_summary=_build_fragment_ai_summary(
            feature_summary=feature_summary,
            affected_count=len(affected_parcel_ids),
            language=language,
        ),
        found_features=feature_summary,
        affected_parcel_ids=_join_lines(affected_parcel_ids),
        affected_addresses=_join_lines(
            _parcel_address(parcels_by_id[parcel_id], language=language)
            for parcel_id in affected_parcel_ids
            if parcel_id in parcels_by_id
        ),
        ai_score=max((score.score for score in scoring_results), default=0),
        ai_confidence=confidence,
        ai_certainty=certainty,
        decision_reason=decision_reason or _default_fragment_decision_reason(language=language),
        uncertainty_comment=uncertainty_comment,
        map_link=map_link,
        source_image_link=source_image_link,
        detailed_review_image_link=detailed_review_image_link,
        annotated_image_link=annotated_image_link,
        status=_localize_row_status(error_message if status == "failed" else "", language=language) if status in {"completed", "failed"} else status,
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
    parcel_findings: list[VisionFinding] | None = None,
    source_image_link: str | None,
    detailed_review_image_link: str | None,
    annotated_image_link: str | None,
    map_link: str | None = None,
    status: str = "completed",
    error_message: str = "",
    export_language: str = "ru",
) -> ParcelReviewRow:
    """Build one customer-facing row for a selected cadastral parcel review."""
    language = normalize_export_language(export_language)
    resolved_findings = list(parcel_findings or [])
    return ParcelReviewRow(
        processed_at=processed_at,
        job_id=job_id,
        region_name=region_name,
        review_mode=_localize_review_mode("cadastral_parcel", language=language),
        chunk_id=chunk_id,
        fragment_id=fragment_id,
        parcel_id=parcel.parcel_id,
        address_text=_parcel_address(parcel, language=language),
        coordinates=_coordinates(parcel),
        ai_score=scoring_result.score,
        ai_confidence=review_result.confidence,
        ai_certainty=_localize_ai_certainty(review_result.ai_certainty_decision, language=language),
        final_status=localize_status(scoring_result.status, language=language),
        found_features=localize_found_features(
            scoring_result,
            parcel_findings=resolved_findings,
            language=language,
        ),
        decision_reason=_localize_stage2_text(review_result.decision_reason, language=language),
        uncertainty_comment=_localize_stage2_text(review_result.uncertainty_comment, language=language),
        map_link=map_link,
        source_image_link=source_image_link,
        detailed_review_image_link=detailed_review_image_link,
        annotated_image_link=annotated_image_link,
        status=_localize_row_status(error_message if status == "failed" else "", language=language) if status in {"completed", "failed"} else status,
        error_message=error_message,
        idempotency_key=f"{job_id}|cadastral_parcel|{parcel.parcel_id}",
    )


def build_selected_chunk_lot_plan_rows(
    *,
    job_id: str,
    region_name: str,
    chunk_id: str,
    chunk_index: int,
    parcels: list[CadastralParcel],
    drive_image_link: str | None = None,
    sheet_link: str | None = None,
    notes: str = "",
) -> list[SelectedChunkLotPlanRow]:
    """Build a stable selected-chunk lot/plan list for the client-facing workbook tab."""
    ordered_parcels = sorted(parcels, key=_selected_chunk_lot_plan_sort_key)
    rows: list[SelectedChunkLotPlanRow] = []
    for parcel_no, parcel in enumerate(ordered_parcels, start=1):
        rows.append(
            SelectedChunkLotPlanRow(
                region_name=region_name,
                chunk=str(chunk_index),
                parcel_no=parcel_no,
                lot_plan=_selected_chunk_lot_plan_label(parcel),
                address_text=_parcel_address(parcel, language="en"),
                parcel_id=parcel.parcel_id,
                drive_image_link=drive_image_link,
                sheet_link=sheet_link,
                notes=notes,
                idempotency_key=f"{job_id}|selected_chunk_lot_plan|{chunk_id}|{parcel.parcel_id}",
            )
        )
    return rows


def group_findings_by_fragment_id(
    fragment_findings: list[tuple[str, list[VisionFinding]]],
) -> dict[str, list[VisionFinding]]:
    """Normalize collected fragment findings into a lookup."""
    grouped: dict[str, list[VisionFinding]] = defaultdict(list)
    for fragment_id, findings in fragment_findings:
        grouped[fragment_id].extend(findings)
    return dict(grouped)


def _build_fragment_label(*, chunk_index: int | None, fragment_index: int | None, language: str) -> str:
    if language == "ru":
        if chunk_index is not None and fragment_index is not None:
            return f"Чанк {chunk_index} / Фрагмент {fragment_index}"
        if fragment_index is not None:
            return f"Фрагмент {fragment_index}"
        if chunk_index is not None:
            return f"Чанк {chunk_index}"
        return "Проверка фрагмента"
    if chunk_index is not None and fragment_index is not None:
        return f"Chunk {chunk_index} / Fragment {fragment_index}"
    if fragment_index is not None:
        return f"Fragment {fragment_index}"
    if chunk_index is not None:
        return f"Chunk {chunk_index}"
    return "Fragment review"


def _build_chunk_ai_summary(*, feature_summary: str, candidate_count: int, parcel_count: int, language: str) -> str:
    if not feature_summary:
        if language == "ru":
            return f"AI не нашёл подтверждённых проблемных признаков в этом фрагменте по {parcel_count} участкам."
        return f"AI found no qualifying neglect signals across {parcel_count} parcels in this fragment."
    if language == "ru":
        return (
            f"AI обнаружил признаки: {feature_summary}. "
            f"На детальную проверку отобрано {candidate_count} участк(ов)."
        )
    return (
        f"AI found {feature_summary} across this fragment. "
        f"{candidate_count} parcel(s) were shortlisted for follow-up review."
    )


def _build_fragment_ai_summary(*, feature_summary: str, affected_count: int, language: str) -> str:
    if not feature_summary:
        return (
            "Детальная проверка фрагмента не выявила подтверждённых проблемных признаков."
            if language == "ru"
            else "Detailed fragment review found no qualifying neglect signals."
        )
    if language == "ru":
        return f"Детальная проверка фрагмента выявила признаки: {feature_summary}. Затронуто участков: {affected_count}."
    return f"Detailed fragment review found {feature_summary} affecting {affected_count} parcel(s)."


def _build_target_area_description(*, chunk_index: int | None, chunk_id: str, fragment_index: int | None, language: str) -> str:
    resolved_chunk = str(chunk_index) if chunk_index is not None else str(chunk_id)
    resolved_fragment = fragment_index or 1
    if language == "ru":
        return f"Выбранный AI-фрагмент {resolved_fragment} внутри чанка {resolved_chunk}."
    return f"Selected AI fragment {resolved_fragment} inside chunk {resolved_chunk}."


def _localize_feature_summary(
    *,
    fragment_scores: list[ScoringResult],
    findings: list[VisionFinding],
    language: str,
) -> str:
    if not fragment_scores:
        return ""
    summarized: list[str] = []
    seen: set[str] = set()
    for score in fragment_scores:
        parcel_findings = [finding for finding in findings if finding.parcel_id == score.parcel_id]
        for label in localize_found_features(score, parcel_findings=parcel_findings, language=language).split(", "):
            normalized = str(label or "").strip()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            summarized.append(normalized)
    if not summarized:
        for score in fragment_scores:
            reason = localize_reason(score, parcel_findings=[], language=language)
            if reason and reason not in seen:
                seen.add(reason)
                summarized.append(reason)
    return ", ".join(summarized)


def _parcel_address(parcel: CadastralParcel, *, language: str) -> str:
    address_text = str(parcel.address_text or "").strip()
    if address_text:
        return address_text
    lot_plan = str(parcel.lot_plan or "").strip()
    if lot_plan:
        return f"Лот/план {lot_plan}" if language == "ru" else f"Lot/Plan {lot_plan}"
    return "Адрес недоступен" if language == "ru" else "Address unavailable"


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


def _join_lines(values) -> str:
    normalized = [str(value).strip() for value in values if str(value).strip()]
    return "\n".join(normalized)


def _average(values: list[float] | tuple[float, ...] | object) -> float:
    normalized = [float(value) for value in values]
    if not normalized:
        return 0.0
    return sum(normalized) / len(normalized)


def _selected_chunk_lot_plan_label(parcel: CadastralParcel) -> str:
    lot_plan = str(parcel.lot_plan or "").strip()
    if lot_plan:
        return lot_plan
    address_text = str(parcel.address_text or "").strip()
    if address_text:
        return address_text
    return str(parcel.parcel_id).strip()


def _selected_chunk_lot_plan_sort_key(parcel: CadastralParcel) -> tuple[object, ...]:
    lot_plan = _normalized_sort_token(parcel.lot_plan)
    address = _normalized_sort_token(parcel.address_text)
    parcel_id = _normalized_sort_token(parcel.parcel_id)
    return (
        "0" if lot_plan else "1",
        _natural_sort_token(lot_plan or address or parcel_id),
        _natural_sort_token(address or lot_plan or parcel_id),
        parcel_id,
    )


def _normalized_sort_token(value: str | None) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _natural_sort_token(value: str) -> tuple[tuple[int, int | str], ...]:
    import re

    parts = re.split(r"(\d+)", value)
    normalized_parts: list[tuple[int, int | str]] = []
    for part in parts:
        if not part:
            continue
        normalized_parts.append((0, int(part)) if part.isdigit() else (1, part))
    return tuple(normalized_parts)


def _localize_review_mode(review_mode: str, *, language: str) -> str:
    if language == "ru":
        return {
            "whole_chunk": "весь чанк",
            "ai_fragment": "AI-фрагмент",
            "cadastral_parcel": "кадастровый участок",
        }.get(review_mode, review_mode)
    return review_mode


def _localize_row_status(error_message: str, *, language: str) -> str:
    if error_message:
        return "ошибка" if language == "ru" else "failed"
    return "завершено" if language == "ru" else "completed"


def _localize_ai_certainty(decision: str, *, language: str) -> str:
    if language == "ru":
        return {
            "clear_sign": "явный признак",
            "probable_sign": "вероятный признак",
            "human_review": "нужна ручная проверка",
        }.get(decision, decision)
    return {
        "clear_sign": "clear sign",
        "probable_sign": "probable sign",
        "human_review": "human review required",
    }.get(decision, decision)


def _localize_stage2_text(value: str, *, language: str) -> str:
    text = str(value or "").strip()
    if not text or language == "en":
        return text
    replacements = {
        "Stage 2 found likely signals for this parcel: ": "Этап 2 выявил вероятные признаки по участку: ",
        "Stage 2 clearly confirmed these signals: ": "Этап 2 уверенно подтвердил признаки: ",
        "AI sees likely evidence, but certainty is not high enough to mark the signal as fully clear.": "AI видит вероятные признаки, но уверенности недостаточно для полностью однозначного вывода.",
        "No major ambiguity detected by AI during detailed review.": "AI не обнаружил существенной неоднозначности при детальной проверке.",
        "AI sees likely evidence.": "AI видит вероятные признаки.",
    }
    localized = text
    for source, target in replacements.items():
        localized = localized.replace(source, target)
    return localized


def _default_fragment_decision_reason(*, language: str) -> str:
    return "Детальная проверка фрагмента завершена." if language == "ru" else "Detailed fragment review completed."

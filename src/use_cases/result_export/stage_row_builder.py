"""Builders for Stage 1 candidate rows and Stage 2 detailed review rows."""
from __future__ import annotations

from src.domain.geo import CadastralParcel
from src.domain.jobs import Stage1CandidateRow, Stage2ReviewRow
from src.domain.scoring import ScoringResult, Stage2ReviewResult


def build_stage1_candidate_rows(
    *,
    job_id: str,
    region_name: str,
    parcels: list[CadastralParcel],
    candidate_results: list[ScoringResult],
    screening_image_links_by_parcel: dict[str, str],
    export_language: str = "ru",
) -> list[Stage1CandidateRow]:
    """Build Stage 1 candidate rows for shortlisted parcels only."""
    language = _normalize_language(export_language)
    parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
    rows: list[Stage1CandidateRow] = []
    for result in candidate_results:
        if result.screening_decision != "candidate":
            continue
        parcel = parcels_by_id.get(result.parcel_id)
        rows.append(
            Stage1CandidateRow(
                job_id=job_id,
                region_name=region_name,
                parcel_id=result.parcel_id,
                address_text=_address_text(parcel, language=language),
                stage1_candidate_signals=_join_values(result.applied_feature_keys),
                stage1_candidate_reason=_localize_stage1_reason(result, language=language),
                screening_confidence=result.confidence,
                screening_image_link=screening_image_links_by_parcel.get(result.parcel_id),
            )
        )
    return rows


def build_stage2_review_rows(
    *,
    job_id: str,
    region_name: str,
    parcels: list[CadastralParcel],
    review_results: list[Stage2ReviewResult],
    screening_image_links_by_parcel: dict[str, str],
    detailed_review_image_links_by_parcel: dict[str, str],
    annotated_image_links_by_parcel: dict[str, str],
    export_language: str = "ru",
) -> list[Stage2ReviewRow]:
    """Build Stage 2 detailed review rows for customer-facing export."""
    language = _normalize_language(export_language)
    parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
    rows: list[Stage2ReviewRow] = []
    for result in review_results:
        parcel = parcels_by_id.get(result.parcel_id)
        rows.append(
            Stage2ReviewRow(
                job_id=job_id,
                region_name=region_name,
                parcel_id=result.parcel_id,
                address_text=_address_text(parcel, language=language),
                stage1_candidate_signals=_join_values(result.stage1_candidate_signals),
                stage2_final_signals=_join_values(result.stage2_final_signals),
                ai_certainty=_localize_ai_certainty(result.ai_certainty_decision, language=language),
                decision_reason=_localize_text(result.decision_reason, language=language),
                uncertainty_comment=_localize_text(result.uncertainty_comment, language=language),
                screening_image_link=screening_image_links_by_parcel.get(result.parcel_id),
                detailed_review_image_link=detailed_review_image_links_by_parcel.get(result.parcel_id),
                annotated_image_link=annotated_image_links_by_parcel.get(result.parcel_id),
                idempotency_key=_make_stage2_review_idempotency_key(
                    job_id=job_id,
                    parcel_id=result.parcel_id,
                ),
            )
        )
    return rows


def _normalize_language(language: str | None) -> str:
    normalized = str(language or "ru").strip().lower()
    return normalized if normalized in {"ru", "en"} else "ru"


def _address_text(parcel: CadastralParcel | None, *, language: str) -> str:
    if parcel is None:
        return "Адрес недоступен" if language == "ru" else "Address unavailable"
    address_text = str(parcel.address_text or "").strip()
    if address_text:
        return address_text
    lot_plan = str(parcel.lot_plan or "").strip()
    if lot_plan:
        return f"Лот/план {lot_plan}" if language == "ru" else f"Lot/Plan {lot_plan}"
    return "Адрес недоступен" if language == "ru" else "Address unavailable"


def _join_values(values: list[str]) -> str:
    return ", ".join(value for value in values if str(value).strip()) or "n/a"


def _localize_stage1_reason(result: ScoringResult, *, language: str) -> str:
    if language == "ru":
        return f"Этап 1: участок отобран по сигналам {', '.join(result.applied_feature_keys)}"
    return result.screening_reason


def _localize_ai_certainty(decision: str, *, language: str) -> str:
    if language == "ru":
        return {
            "clear_sign": "явный признак",
            "probable_sign": "вероятный признак",
            "human_review": "нужен человеческий взгляд",
        }.get(decision, decision)
    return {
        "clear_sign": "clear sign",
        "probable_sign": "probable sign",
        "human_review": "human review required",
    }.get(decision, decision)


def _localize_text(value: str, *, language: str) -> str:
    return value if language == "en" else value


def _make_stage2_review_idempotency_key(*, job_id: str, parcel_id: str) -> str:
    return f"{job_id}|{parcel_id}|stage2"

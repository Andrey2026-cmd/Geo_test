"""Result row builder for parcel-level exports."""
from __future__ import annotations

from collections import defaultdict

from src.domain.geo import CadastralParcel
from src.domain.imagery import VisionFinding
from src.domain.jobs import ResultRow
from src.domain.scoring import ScoringResult
from src.use_cases.result_export.localization import (
    localize_found_features,
    localize_candidate_reason,
    localize_review_stage,
    localize_screening_decision,
    localize_reason,
    localize_status,
    normalize_export_language,
)


def build_result_rows(
    *,
    job_id: str,
    region_name: str,
    analysis_parcel_ids: list[str],
    parcels: list[CadastralParcel],
    source_image_link: str | None,
    findings: list[VisionFinding],
    scoring_results: list[ScoringResult],
    export_language: str = "ru",
) -> list[ResultRow]:
    """Build one customer-facing result row per analyzed parcel."""
    resolved_language = normalize_export_language(export_language)
    findings_by_parcel: dict[str, list[VisionFinding]] = defaultdict(list)
    for finding in findings:
        findings_by_parcel[finding.parcel_id].append(finding)

    parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
    scoring_by_parcel = {result.parcel_id: result for result in scoring_results}
    rows: list[ResultRow] = []
    for parcel_id in analysis_parcel_ids:
        scoring_result = scoring_by_parcel.get(parcel_id)
        if scoring_result is None:
            continue
        parcel = parcels_by_id.get(parcel_id)
        parcel_findings = findings_by_parcel.get(scoring_result.parcel_id, [])
        coordinates = _coordinates_summary(parcel_findings, language=resolved_language)
        rows.append(
            ResultRow(
                job_id=job_id,
                region_name=region_name,
                parcel_id=scoring_result.parcel_id,
                address_text=_address_text(parcel, language=resolved_language),
                coordinates=coordinates,
                found_features=localize_found_features(
                    scoring_result,
                    parcel_findings=parcel_findings,
                    language=resolved_language,
                ),
                confidence=scoring_result.confidence,
                score=scoring_result.score,
                status=localize_status(scoring_result.status, language=resolved_language),
                review_stage=localize_review_stage(scoring_result.review_stage, language=resolved_language),
                candidate_decision=localize_screening_decision(
                    scoring_result.screening_decision,
                    language=resolved_language,
                ),
                candidate_reason=localize_candidate_reason(
                    scoring_result,
                    language=resolved_language,
                ),
                reason=localize_reason(
                    scoring_result,
                    parcel_findings=parcel_findings,
                    language=resolved_language,
                ),
                source_image_link=source_image_link,
                annotated_image_link=None,
            )
        )
    return rows


def _coordinates_summary(findings: list[VisionFinding], *, language: str) -> str:
    if not findings:
        return "н/д" if language == "ru" else "n/a"
    zone = findings[0].image_zone
    return f"{zone.x},{zone.y},{zone.width},{zone.height}"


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

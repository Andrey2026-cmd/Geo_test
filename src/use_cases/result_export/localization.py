"""Customer-facing localization helpers for result export rows."""
from __future__ import annotations

from src.domain.imagery import VisionFinding
from src.domain.scoring import ScoringResult

SupportedExportLanguage = str

_STATUS_LABELS: dict[str, dict[str, str]] = {
    "ru": {
        "high_priority": "высокий приоритет",
        "medium_priority": "средний приоритет",
        "low_priority": "низкий приоритет",
        "no_action": "признаки не обнаружены",
    },
    "en": {
        "high_priority": "high_priority",
        "medium_priority": "medium_priority",
        "low_priority": "low_priority",
        "no_action": "no_action",
    },
}

_SCREENING_DECISION_LABELS: dict[str, dict[str, str]] = {
    "ru": {
        "candidate": "кандидат",
        "screened_out": "отсеян на этапе 1",
    },
    "en": {
        "candidate": "candidate",
        "screened_out": "screened_out",
    },
}


def normalize_export_language(language: str | None) -> str:
    """Return a supported export language code."""
    normalized = (language or "ru").strip().lower()
    if normalized not in {"ru", "en"}:
        return "ru"
    return normalized


def localize_status(status: str, *, language: str) -> str:
    """Translate the customer-facing parcel status."""
    resolved_language = normalize_export_language(language)
    return _STATUS_LABELS[resolved_language].get(status, status)


def localize_screening_decision(decision: str, *, language: str) -> str:
    """Translate the customer-facing candidate decision."""
    resolved_language = normalize_export_language(language)
    return _SCREENING_DECISION_LABELS[resolved_language].get(decision, decision)


def localize_review_stage(review_stage: str, *, language: str) -> str:
    """Translate the current parcel review stage."""
    resolved_language = normalize_export_language(language)
    if resolved_language == "ru":
        if review_stage == "stage1_screening":
            return "этап 1: первичный отбор"
        if review_stage == "stage2_detailed_review":
            return "этап 2: детальный разбор"
    return review_stage


def localize_candidate_reason(scoring_result: ScoringResult, *, language: str) -> str:
    """Translate the customer-facing candidate reason."""
    resolved_language = normalize_export_language(language)
    if scoring_result.screening_decision == "candidate":
        if resolved_language == "ru":
            return f"Участок отобран на этапе 1 по признакам: {', '.join(scoring_result.applied_feature_keys)}"
        return scoring_result.screening_reason
    if resolved_language == "ru":
        return "На этапе 1 участок не отобран: подтвержденные сигналы проблемности не обнаружены"
    return scoring_result.screening_reason


def localize_reason(
    scoring_result: ScoringResult,
    *,
    parcel_findings: list[VisionFinding],
    language: str,
) -> str:
    """Translate the customer-facing explanation for the result row."""
    resolved_language = normalize_export_language(language)
    if not scoring_result.applied_feature_keys:
        if resolved_language == "ru":
            return "Подтвержденные признаки не обнаружены"
        return "No qualifying findings"
    labels = _feature_labels(parcel_findings, scoring_result, language=resolved_language)
    if resolved_language == "ru":
        return f"Обнаружены признаки: {', '.join(labels)}"
    return ", ".join(labels)


def localize_found_features(
    scoring_result: ScoringResult,
    *,
    parcel_findings: list[VisionFinding],
    language: str,
) -> str:
    """Build the customer-facing found-features cell value."""
    labels = _feature_labels(parcel_findings, scoring_result, language=language)
    return ", ".join(labels)


def _feature_labels(
    parcel_findings: list[VisionFinding],
    scoring_result: ScoringResult,
    *,
    language: str,
) -> list[str]:
    findings_by_key = {finding.feature.feature_key: finding for finding in parcel_findings}
    labels: list[str] = []
    for feature_key in scoring_result.applied_feature_keys:
        finding = findings_by_key.get(feature_key)
        if finding is None:
            labels.append(feature_key)
            continue
        labels.append(_localize_feature_label(finding.feature.feature_label, language=language))
    return labels


def _localize_feature_label(feature_label: str, *, language: str) -> str:
    resolved_language = normalize_export_language(language)
    if resolved_language != "ru":
        return feature_label

    translations = {
        "Green pool": "зеленый бассейн",
        "Black pool": "черный бассейн",
        "Empty pool": "пустой бассейн",
        "Damaged roof": "поврежденная крыша",
        "Junk": "захламление",
    }
    return translations.get(feature_label, feature_label)

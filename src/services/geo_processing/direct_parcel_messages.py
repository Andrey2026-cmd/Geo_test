"""Telegram text builders for direct lot/plan review."""
from __future__ import annotations

from src.domain.geo import CadastralParcel, OfficialRegion
from src.domain.jobs import ProcessingJob
from src.use_cases.task_status import build_review_mode_keyboard


def direct_parcel_query_prompt(*, language: str) -> str:
    if language == "en":
        return "Enter the lot/plan or address for direct review. Use Back to cancel."
    return "Введите lot/plan или адрес для точечной проверки. Нажмите «Возврат», чтобы отменить."


def direct_parcel_not_found_prompt(*, query: str, language: str) -> str:
    if language == "en":
        return f"No parcel matches were found for '{query}'. Enter another lot/plan or address."
    return f"По запросу «{query}» участок не найден. Введите другой lot/plan или адрес."


def direct_parcel_confirmation_prompt(labels: list[str], *, language: str) -> str:
    lines = [
        "Multiple parcel matches were found. Reply with the option number:" if language == "en"
        else "Найдено несколько участков. Ответьте номером варианта:"
    ]
    for index, label in enumerate(labels, start=1):
        lines.append(f"{index}. {label}")
    return "\n".join(lines)


def direct_parcel_lookup_failed_prompt(*, language: str) -> str:
    if language == "en":
        return "The selected parcel could not be reloaded. Enter the lot/plan or address again."
    return "Не удалось повторно загрузить выбранный участок. Введите lot/plan или адрес ещё раз."


def direct_parcel_cancelled_message(*, language: str) -> str:
    if language == "en":
        return "Direct lot/plan review was cancelled. Start a new region flow or choose Check Lot/Plan again."
    return "Точечная проверка lot/plan отменена. Запустите новый сценарий или снова выберите «Проверить lot/plan»."


def direct_parcel_started_message(
    *,
    job_id: str,
    parcel: CadastralParcel,
    region: OfficialRegion,
    language: str,
) -> str:
    parcel_label = _parcel_message_label(parcel)
    if language == "en":
        return "\n".join(
            [
                "Direct lot/plan review started.",
                f"Job ID: {job_id}",
                f"Region: {region.official_name}",
                f"Parcel: {parcel_label}",
            ]
        )
    return "\n".join(
        [
            "Запущена точечная проверка lot/plan.",
            f"Job ID: {job_id}",
            f"Район: {region.official_name}",
            f"Участок: {parcel_label}",
        ]
    )


def direct_parcel_completed_message(
    *,
    job: ProcessingJob,
    parcel: CadastralParcel,
    region: OfficialRegion,
    language: str,
) -> str:
    parcel_label = _parcel_message_label(parcel)
    if language == "en":
        lines = [
            "Direct lot/plan review finished." if job.status != "failed" else "Direct lot/plan review failed.",
            f"Job ID: {job.job_id}",
            f"Region: {region.official_name}",
            f"Parcel: {parcel_label}",
            f"Status: {job.status}",
        ]
    else:
        lines = [
            "Точечная проверка lot/plan завершена." if job.status != "failed" else "Точечная проверка lot/plan завершилась ошибкой.",
            f"Job ID: {job.job_id}",
            f"Район: {region.official_name}",
            f"Участок: {parcel_label}",
            f"Статус: {job.status}",
        ]
    lines.extend(_build_direct_review_summary_lines(job=job, language=language))
    return "\n".join(lines)


def direct_parcel_cancelled_reply_markup(*, language: str) -> dict[str, object]:
    """Return the root review keyboard after direct parcel cancellation."""
    return build_review_mode_keyboard(language=language)


def _build_direct_review_summary_lines(*, job: ProcessingJob, language: str) -> list[str]:
    """Build a compact customer-facing summary for a direct parcel review."""
    lines: list[str] = []
    if job.direct_review_found is not None:
        lines.append(
            "Found: yes" if language == "en" and job.direct_review_found else
            "Found: no" if language == "en" else
            f"Обнаружено: {'да' if job.direct_review_found else 'нет'}"
        )
    if job.direct_review_priority:
        priority = _localize_priority(job.direct_review_priority, language=language)
        lines.append(f"Priority: {priority}" if language == "en" else f"Приоритет: {priority}")
    if job.direct_review_ai_score is not None:
        lines.append(f"AI score: {job.direct_review_ai_score}")
    if job.direct_review_ai_confidence is not None:
        lines.append(f"AI confidence: {job.direct_review_ai_confidence:.2f}")
    if job.direct_review_ai_certainty:
        certainty = _localize_certainty(job.direct_review_ai_certainty, language=language)
        lines.append(f"AI certainty: {certainty}" if language == "en" else f"Уверенность AI: {certainty}")
    if job.direct_review_found_features:
        lines.append(f"Found features: {job.direct_review_found_features}" if language == "en" else f"Признаки: {job.direct_review_found_features}")
    if job.direct_review_decision_reason:
        lines.append(f"Decision reason: {job.direct_review_decision_reason}" if language == "en" else f"Причина: {job.direct_review_decision_reason}")
    if job.direct_review_uncertainty_comment:
        lines.append(f"Uncertainty: {job.direct_review_uncertainty_comment}" if language == "en" else f"Неоднозначность: {job.direct_review_uncertainty_comment}")
    return lines


def _localize_priority(priority: str, *, language: str) -> str:
    if language == "en":
        return {
            "high_priority": "high",
            "medium_priority": "medium",
            "low_priority": "low",
            "no_action": "none",
        }.get(priority, priority)
    return {
        "high_priority": "высокий",
        "medium_priority": "средний",
        "low_priority": "низкий",
        "no_action": "нет",
    }.get(priority, priority)


def _localize_certainty(certainty: str, *, language: str) -> str:
    if language == "en":
        return {
            "clear_sign": "clear sign",
            "probable_sign": "probable sign",
            "human_review": "human review required",
        }.get(certainty, certainty)
    return {
        "clear_sign": "ясный признак",
        "probable_sign": "вероятный признак",
        "human_review": "нужна ручная проверка",
    }.get(certainty, certainty)


def _parcel_message_label(parcel: CadastralParcel) -> str:
    """Return a compact stable parcel label for Telegram messages."""
    lot_plan = str(parcel.lot_plan or "").strip()
    address = str(parcel.address_text or "").strip()
    if lot_plan and address:
        return f"{lot_plan} | {address}"
    if lot_plan:
        return lot_plan
    if address:
        return address
    return str(parcel.parcel_id).strip()

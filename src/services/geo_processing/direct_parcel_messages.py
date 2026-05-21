"""Telegram text builders for direct cadastral parcel review."""
from __future__ import annotations

from src.domain.geo import CadastralParcel, OfficialRegion
from src.domain.jobs import ProcessingJob
from src.use_cases.task_status import build_review_mode_keyboard


def direct_parcel_query_prompt(*, language: str) -> str:
    if language == "en":
        return "Enter the lot/plan or address for direct review. Use Back to cancel."
    return "Введите lot/plan или адрес для точечного анализа. Нажмите «Возврат», чтобы отменить."


def direct_parcel_not_found_prompt(*, query: str, language: str) -> str:
    if language == "en":
        return f"No parcel matches were found for '{query}'. Enter another lot/plan or address."
    return f"По запросу «{query}» участок не найден. Введите другой lot/plan или адрес."


def direct_parcel_confirmation_prompt(labels: list[str], *, language: str) -> str:
    lines = [
        ("Multiple parcel matches were found. Reply with the option number:" if language == "en" else "Найдено несколько участков. Ответьте номером варианта:")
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
        return "Direct cadastral review was cancelled. Start a new region flow or choose Cadastral Address again."
    return "Точечный кадастровый анализ отменён. Запустите новый сценарий или снова выберите «Кадастровый адрес»."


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
                "Direct cadastral review started.",
                f"Job ID: {job_id}",
                f"Region: {region.official_name}",
                f"Parcel: {parcel_label}",
            ]
        )
    return "\n".join(
        [
            "Запущен точечный кадастровый анализ.",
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
        return "\n".join(
            [
                "Direct cadastral review finished." if job.status != "failed" else "Direct cadastral review failed.",
                f"Job ID: {job.job_id}",
                f"Region: {region.official_name}",
                f"Parcel: {parcel_label}",
                f"Status: {job.status}",
            ]
        )
    return "\n".join(
        [
            "Точечный кадастровый анализ завершён." if job.status != "failed" else "Точечный кадастровый анализ завершился ошибкой.",
            f"Job ID: {job.job_id}",
            f"Район: {region.official_name}",
            f"Участок: {parcel_label}",
            f"Статус: {job.status}",
        ]
    )


def direct_parcel_cancelled_reply_markup(*, language: str) -> dict[str, object]:
    """Return the root review keyboard after direct parcel cancellation."""
    return build_review_mode_keyboard(language=language)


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

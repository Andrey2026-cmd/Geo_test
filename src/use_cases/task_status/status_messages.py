"""User-visible response builders for the Geo-AI Telegram channel."""
from __future__ import annotations

from src.domain.geo import RegionChunkMap
from src.domain.jobs import ProcessingJob
from src.use_cases.task_status.main_menu_messages import MAIN_MENU_CHUNK_EN, MAIN_MENU_CHUNK_RU

_MENU_AREA_RU = "????"
_MENU_FRAGMENT_RU = "Фрагмент"
_MENU_CADASTRE_RU = "Проверить lot/plan"
_MENU_BACK_RU = "Возврат"
_MENU_SELECT_CHUNK_RU = "Выбрать чанк"

_MENU_AREA_EN = "Chunk"
_MENU_FRAGMENT_EN = "Fragment"
_MENU_CADASTRE_EN = "Check Lot/Plan"
_MENU_BACK_EN = "Back"
_MENU_SELECT_CHUNK_EN = "Choose Chunk"
_MENU_RETRY_BATCH_RU = "Повторить батч"
_MENU_RETRY_BATCH_EN = "Retry Batch"
_MENU_RESTART_CHUNK_RU = "Перезапустить chunk"
_MENU_RESTART_CHUNK_EN = "Restart Chunk"
_MENU_WHOLE_CHUNK_REVIEW_RU = "Проверить весь чанк"
_MENU_WHOLE_CHUNK_REVIEW_EN = "Check Whole Chunk"


def _lang(language: str | None) -> str:
    normalized = str(language or "ru").strip().lower()
    return normalized if normalized in {"ru", "en"} else "ru"


def build_start_message(*, language: str = "ru") -> str:
    """Return the onboarding text for the Telegram control channel."""
    if _lang(language) == "en":
        return (
            "GeoProperty Scout QLD is connected.\n"
            "Write a suburb name to prepare its chunk map.\n"
            "Then tell me which chunk to process, for example: Carrara chunk 2.\n"
            "You can also ask for status or the latest result in plain language."
        )
    return (
        "GeoProperty Scout QLD подключен.\n"
        "Напишите название района, чтобы подготовить карту чанков.\n"
        "Потом укажите, какой чанк обработать, например: Carrara chunk 2.\n"
        "Статус и результат тоже можно запрашивать обычным текстом."
    )


def build_help_message(*, language: str = "ru") -> str:
    """Return the current supported natural-language interaction model."""
    if _lang(language) == "en":
        return (
            "Examples:\n"
            "Carrara\n"
            "Show the chunk map for Carrara\n"
            "Process Carrara chunk 2\n"
            "Process Carrara chunks 1 and 3\n"
            "Show status for Carrara\n"
            "Show the latest result"
        )
    return (
        "Примеры:\n"
        "Carrara\n"
        "Покажи карту чанков Carrara\n"
        "Обработай Carrara chunk 2\n"
        "Обработай Carrara chunks 1 и 3\n"
        "Покажи статус Carrara\n"
        "Покажи последний результат"
    )


def build_new_task_ack_message(job: ProcessingJob, *, language: str = "ru") -> str:
    """Return the first backend acknowledgment after a task record is created."""
    requested = ", ".join(job.requested_regions)
    if _lang(language) == "en":
        return "\n".join(
            [
                "Task created.",
                f"Job ID: {job.job_id}",
                f"Requested region input: {requested}",
                f"Current status: {job.status}",
            ]
        )
    return "\n".join(
        [
            "Задача создана.",
            f"Job ID: {job.job_id}",
            f"Запрошенный район: {requested}",
            f"Текущий статус: {job.status}",
        ]
    )


def build_region_received_message(job: ProcessingJob, *, region_name: str, language: str = "ru") -> str:
    """Return an immediate acknowledgment before parcel/chunk-map loading begins."""
    if _lang(language) == "en":
        return "\n".join(
            [
                "Region accepted.",
                f"Job ID: {job.job_id}",
                f"Region: {region_name}",
                "Preparing the chunk map now.",
            ]
        )
    return "\n".join(
        [
            "Район принят в обработку.",
            f"Job ID: {job.job_id}",
            f"Район: {region_name}",
            "Сейчас подготовлю карту чанков.",
        ]
    )


def build_chunk_map_ready_message(job: ProcessingJob, *, language: str = "ru") -> str:
    """Return the message after the backend prepares a persistent chunk map."""
    if _lang(language) == "en":
        lines = [
            "Region chunk map is ready.",
            f"Job ID: {job.job_id}",
            f"Confirmed region: {job.selected_region_name}",
            f"Current status: {job.status}",
        ]
        if job.parcel_count is not None:
            lines.append(f"Parcels in region: {job.parcel_count}")
        if job.chunk_count is not None:
            lines.append(f"Chunk count: {job.chunk_count}")
        if job.chunk_map_link:
            lines.append(f"Chunk map: {job.chunk_map_link}")
        lines.append("Reply with a chunk number, then choose a review mode: whole chunk / lot-plan / address")
        return "\n".join(lines)

    lines = [
        "Карта чанков района готова.",
        f"Job ID: {job.job_id}",
        f"Подтвержденный район: {job.selected_region_name}",
        f"Текущий статус: {job.status}",
    ]
    if job.parcel_count is not None:
        lines.append(f"Участков в районе: {job.parcel_count}")
    if job.chunk_count is not None:
        lines.append(f"Количество чанков: {job.chunk_count}")
    if job.chunk_map_link:
        lines.append(f"Карта чанков: {job.chunk_map_link}")
    lines.append("Напишите, какой чанк запускать, например: Carrara chunk 2")
    return "\n".join(lines)


def build_chunk_map_status_message(
    region_name: str,
    chunk_map: RegionChunkMap,
    *,
    language: str = "ru",
) -> str:
    """Return the persisted per-region chunk status summary."""
    completed = [str(chunk.chunk_index) for chunk in chunk_map.chunks if chunk.status == "completed"]
    partial = [str(chunk.chunk_index) for chunk in chunk_map.chunks if chunk.status == "partial"]
    failed = [str(chunk.chunk_index) for chunk in chunk_map.chunks if chunk.status == "failed"]
    pending = [str(chunk.chunk_index) for chunk in chunk_map.chunks if chunk.status == "not_started"]

    if _lang(language) == "en":
        lines = [
            f"Chunk status for {region_name}:",
            f"Chunk count: {chunk_map.chunk_count}",
        ]
        if chunk_map.map_image_link:
            lines.append(f"Chunk map: {chunk_map.map_image_link}")
        lines.append(f"Completed: {', '.join(completed) if completed else '-'}")
        lines.append(f"Partial: {', '.join(partial) if partial else '-'}")
        lines.append(f"Failed: {', '.join(failed) if failed else '-'}")
        lines.append(f"Not started: {', '.join(pending) if pending else '-'}")
        return "\n".join(lines)

    lines = [
        f"Статус чанков для {region_name}:",
        f"Количество чанков: {chunk_map.chunk_count}",
    ]
    if chunk_map.map_image_link:
        lines.append(f"Карта чанков: {chunk_map.map_image_link}")
    lines.append(f"Завершены: {', '.join(completed) if completed else '-'}")
    lines.append(f"Частично: {', '.join(partial) if partial else '-'}")
    lines.append(f"С ошибкой: {', '.join(failed) if failed else '-'}")
    lines.append(f"Не запускались: {', '.join(pending) if pending else '-'}")
    return "\n".join(lines)


def build_chunk_processing_started_message(job: ProcessingJob, *, language: str = "ru") -> str:
    """Return the immediate acknowledgment after selected chunk processing starts."""
    chunk_text = ", ".join(str(item) for item in job.selected_chunk_ids) or "-"
    if _lang(language) == "en":
        lines = [
            "Selected chunk processing started.",
            f"Job ID: {job.job_id}",
            f"Region: {job.selected_region_name}",
            f"Chunks: {chunk_text}",
            f"Current status: {job.status}",
        ]
        if job.stage1_total_parcel_count is not None:
            lines.append(f"Total lot/plans: {job.stage1_total_parcel_count}")
        if job.batch_size is not None:
            lines.append(f"Batch size: {job.batch_size}")
        if job.total_batches is not None:
            lines.append(f"Total batches: {job.total_batches}")
        return "\n".join(lines)
    lines = [
        "Запущена обработка выбранных чанков.",
        f"Job ID: {job.job_id}",
        f"Район: {job.selected_region_name}",
        f"Чанки: {chunk_text}",
        f"Текущий статус: {job.status}",
    ]
    if job.stage1_total_parcel_count is not None:
        lines.append(f"Всего lot/plan: {job.stage1_total_parcel_count}")
    if job.batch_size is not None:
        lines.append(f"Размер батча: {job.batch_size}")
    if job.total_batches is not None:
        lines.append(f"Всего батчей: {job.total_batches}")
    return "\n".join(lines)


def build_chunk_batch_progress_message(job: ProcessingJob, *, language: str = "ru") -> str:
    """Return a human-readable batch progress update for whole-chunk conveyor execution."""
    completed_batches_text = "-"
    if job.completed_batches is not None and job.total_batches is not None:
        completed_batches_text = f"{job.completed_batches}/{job.total_batches}"

    if _lang(language) == "en":
        lines = [
            "Chunk batch progress.",
            f"Job ID: {job.job_id}",
            f"Region: {job.selected_region_name}",
            f"Chunk: {', '.join(str(item) for item in job.selected_chunk_ids) or '-'}",
            f"Completed batches: {completed_batches_text}",
            f"Current status: {job.batch_run_status or job.status}",
        ]
        if job.stage1_current_batch_parcel_count is not None:
            lines.append(f"Lot/plans in batch: {job.stage1_current_batch_parcel_count}")
        if job.stage1_processed_parcel_count is not None and job.stage1_total_parcel_count is not None:
            lines.append(
                f"Processed lot/plans: {job.stage1_processed_parcel_count}/{job.stage1_total_parcel_count}"
            )
        if job.stage1_last_batch_candidate_count is not None:
            lines.append(f"Candidates in batch: {job.stage1_last_batch_candidate_count}")
        if job.stage1_candidate_count is not None:
            lines.append(f"Candidates total: {job.stage1_candidate_count}")
        if job.stage2_review_count is not None:
            lines.append(f"Stage 2 reviewed parcels: {job.stage2_review_count}")
        if job.failed_batch_index is not None:
            lines.append(f"Failed batch: {job.failed_batch_index}")
        return "\n".join(lines)

    lines = [
        "Прогресс обработки чанка.",
        f"Job ID: {job.job_id}",
        f"Район: {job.selected_region_name}",
        f"Чанк: {', '.join(str(item) for item in job.selected_chunk_ids) or '-'}",
        f"Завершено батчей: {completed_batches_text}",
        f"Текущий статус: {job.batch_run_status or job.status}",
    ]
    if job.stage1_current_batch_parcel_count is not None:
        lines.append(f"Лот/планов в батче: {job.stage1_current_batch_parcel_count}")
    if job.stage1_processed_parcel_count is not None and job.stage1_total_parcel_count is not None:
        lines.append(
            f"Обработано lot/plan: {job.stage1_processed_parcel_count}/{job.stage1_total_parcel_count}"
        )
    if job.stage1_last_batch_candidate_count is not None:
        lines.append(f"Кандидатов в батче: {job.stage1_last_batch_candidate_count}")
    if job.stage1_candidate_count is not None:
        lines.append(f"Кандидатов всего: {job.stage1_candidate_count}")
    if job.stage2_review_count is not None:
        lines.append(f"Проверено на stage 2: {job.stage2_review_count}")
    if job.failed_batch_index is not None:
        lines.append(f"Проблемный батч: {job.failed_batch_index}")
    return "\n".join(lines)


def build_task_confirmed_message(job: ProcessingJob, *, language: str = "ru") -> str:
    """Return the completion message after explicit chunk processing."""
    chunk_text = ", ".join(str(item) for item in job.selected_chunk_ids) or "-"
    if _lang(language) == "en":
        title = "Chunk processing failed." if job.status == "failed" else "Chunk processing finished."
        lines = [
            title,
            f"Job ID: {job.job_id}",
            f"Region: {job.selected_region_name}",
            f"Chunks: {chunk_text}",
            f"Current status: {job.status}",
        ]
        if job.parcel_count is not None:
            lines.append(f"Parcels in region: {job.parcel_count}")
        if job.stage1_total_parcel_count is not None:
            lines.append(f"Stage 1 lot/plans: {job.stage1_total_parcel_count}")
        if job.stage1_processed_parcel_count is not None:
            lines.append(f"Stage 1 processed lot/plans: {job.stage1_processed_parcel_count}")
        if job.stage1_planning_image_link:
            lines.append(f"Stage 1 planning image: {job.stage1_planning_image_link}")
        if job.stage1_candidate_count is not None:
            lines.append(f"Stage 1 candidates: {job.stage1_candidate_count}")
        if job.stage2_review_count is not None:
            lines.append(f"Stage 2 reviewed parcels: {job.stage2_review_count}")
        if job.completed_batches is not None and job.total_batches is not None:
            lines.append(f"Completed batches: {job.completed_batches}/{job.total_batches}")
        if job.failed_batch_index is not None:
            lines.append(f"Failed batch: {job.failed_batch_index}")
        if job.stage1_sheet_exported:
            lines.append("Stage 1 sheet export: completed")
        if job.stage2_sheet_exported:
            lines.append("Stage 2 sheet export: completed")
        elif job.results_sheet_exported:
            lines.append("Results sheet export: completed")
        return "\n".join(lines)

    lines = [
        "Обработка чанка завершена." if job.status != "failed" else "Обработка чанка завершилась с ошибкой.",
        f"Job ID: {job.job_id}",
        f"Район: {job.selected_region_name}",
        f"Чанки: {chunk_text}",
        f"Текущий статус: {job.status}",
    ]
    if job.parcel_count is not None:
        lines.append(f"Участков в районе: {job.parcel_count}")
    if job.stage1_total_parcel_count is not None:
        lines.append(f"Лот/планов stage 1: {job.stage1_total_parcel_count}")
    if job.stage1_processed_parcel_count is not None:
        lines.append(f"Обработано lot/plan stage 1: {job.stage1_processed_parcel_count}")
    if job.stage1_planning_image_link:
        lines.append(f"Картинка разбивки stage 1: {job.stage1_planning_image_link}")
    if job.stage1_candidate_count is not None:
        lines.append(f"Кандидатов stage 1: {job.stage1_candidate_count}")
    if job.stage2_review_count is not None:
        lines.append(f"Проверено на stage 2: {job.stage2_review_count}")
    if job.completed_batches is not None and job.total_batches is not None:
        lines.append(f"Завершено батчей: {job.completed_batches}/{job.total_batches}")
    if job.failed_batch_index is not None:
        lines.append(f"Проблемный батч: {job.failed_batch_index}")
    if job.stage1_sheet_exported:
        lines.append("Экспорт Stage 1: завершён")
    if job.stage2_sheet_exported:
        lines.append("Экспорт Stage 2: завершён")
    elif job.results_sheet_exported:
        lines.append("Экспорт результатов: завершён")
    return "\n".join(lines)


def build_review_mode_keyboard(*, language: str = "ru") -> dict[str, object]:
    """Return the main review-mode selection keyboard."""
    if _lang(language) == "en":
        rows = [
            [{"text": _MENU_WHOLE_CHUNK_REVIEW_EN}],
            [{"text": _MENU_CADASTRE_EN}],
            [{"text": _MENU_BACK_EN}],
        ]
    else:
        rows = [
            [{"text": _MENU_WHOLE_CHUNK_REVIEW_RU}],
            [{"text": _MENU_CADASTRE_RU}],
            [{"text": _MENU_BACK_RU}],
        ]
    return {
        "keyboard": rows,
        "resize_keyboard": True,
        "one_time_keyboard": False,
    }


def build_return_only_keyboard(*, language: str = "ru") -> dict[str, object]:
    """Return a one-button keyboard for stepping back into the review menu."""
    text = _MENU_BACK_EN if _lang(language) == "en" else _MENU_BACK_RU
    return {
        "keyboard": [[{"text": text}]],
        "resize_keyboard": True,
        "one_time_keyboard": False,
    }


def build_chunk_selection_keyboard(*, language: str = "ru") -> dict[str, object]:
    """Return the keyboard shown after the region chunk map is ready."""
    if _lang(language) == "en":
        rows = [
            [{"text": _MENU_SELECT_CHUNK_EN}],
            [{"text": _MENU_BACK_EN}],
        ]
    else:
        rows = [
            [{"text": _MENU_SELECT_CHUNK_RU}],
            [{"text": _MENU_BACK_RU}],
        ]
    return {
        "keyboard": rows,
        "resize_keyboard": True,
        "one_time_keyboard": False,
    }


def build_failed_chunk_recovery_keyboard(*, language: str = "ru") -> dict[str, object]:
    """Return recovery actions for a failed whole-chunk batch."""
    if _lang(language) == "en":
        rows = [
            [{"text": _MENU_RETRY_BATCH_EN}],
            [{"text": _MENU_RESTART_CHUNK_EN}],
            [{"text": _MENU_BACK_EN}],
        ]
    else:
        rows = [
            [{"text": _MENU_RETRY_BATCH_RU}],
            [{"text": _MENU_RESTART_CHUNK_RU}],
            [{"text": _MENU_BACK_RU}],
        ]
    return {
        "keyboard": rows,
        "resize_keyboard": True,
        "one_time_keyboard": False,
    }


def build_status_message(job: ProcessingJob | None, *, language: str = "ru") -> str:
    """Return the status message for the latest task."""
    if job is None:
        return (
            "No tasks have been created for this chat yet."
            if _lang(language) == "en"
            else "??? ????? ???? ???? ?? ??????? ?? ????? ??????."
        )

    requested = ", ".join(job.requested_regions)
    chunk_text = ", ".join(str(item) for item in job.selected_chunk_ids)

    if _lang(language) == "en":
        lines = [
            "Latest task status:",
            f"Job ID: {job.job_id}",
            f"Status: {job.status}",
            f"Requested region input: {requested}",
            f"Updated at: {job.updated_at}",
        ]
        if job.selected_region_name:
            lines.append(f"Confirmed region: {job.selected_region_name}")
        if job.chunk_count is not None:
            lines.append(f"Chunk count: {job.chunk_count}")
        if chunk_text:
            lines.append(f"Selected chunks: {chunk_text}")
        if job.chunk_map_link:
            lines.append(f"Chunk map: {job.chunk_map_link}")
        if job.stage1_planning_image_link:
            lines.append(f"Stage 1 planning image: {job.stage1_planning_image_link}")
        if job.parcel_count is not None:
            lines.append(f"Parcel count: {job.parcel_count}")
        if job.stage1_total_parcel_count is not None:
            lines.append(f"Stage 1 lot/plans: {job.stage1_total_parcel_count}")
        if job.stage1_processed_parcel_count is not None:
            lines.append(f"Stage 1 processed lot/plans: {job.stage1_processed_parcel_count}")
        if job.stage1_candidate_count is not None:
            lines.append(f"Stage 1 candidates: {job.stage1_candidate_count}")
        if job.stage2_review_count is not None:
            lines.append(f"Stage 2 reviewed parcels: {job.stage2_review_count}")
        if job.completed_batches is not None and job.total_batches is not None:
            lines.append(f"Completed batches: {job.completed_batches}/{job.total_batches}")
        if job.current_batch_index is not None and job.total_batches is not None:
            lines.append(f"Current batch: {job.current_batch_index}/{job.total_batches}")
        if job.failed_batch_index is not None:
            lines.append(f"Failed batch: {job.failed_batch_index}")
        return "\n".join(lines)

    lines = [
        "Последний статус задачи:",
        f"Job ID: {job.job_id}",
        f"Статус: {job.status}",
        f"Запрошенный район: {requested}",
        f"Обновлено: {job.updated_at}",
    ]
    if job.selected_region_name:
        lines.append(f"Подтверждённый район: {job.selected_region_name}")
    if job.chunk_count is not None:
        lines.append(f"Количество чанков: {job.chunk_count}")
    if chunk_text:
        lines.append(f"Выбранные чанки: {chunk_text}")
    if job.chunk_map_link:
        lines.append(f"Карта чанков: {job.chunk_map_link}")
    if job.stage1_planning_image_link:
        lines.append(f"Картинка разбивки stage 1: {job.stage1_planning_image_link}")
    if job.parcel_count is not None:
        lines.append(f"Количество участков: {job.parcel_count}")
    if job.stage1_total_parcel_count is not None:
        lines.append(f"Лот/планов stage 1: {job.stage1_total_parcel_count}")
    if job.stage1_processed_parcel_count is not None:
        lines.append(f"Обработано lot/plan stage 1: {job.stage1_processed_parcel_count}")
    if job.stage1_candidate_count is not None:
        lines.append(f"Кандидатов stage 1: {job.stage1_candidate_count}")
    if job.stage2_review_count is not None:
        lines.append(f"Проверено на stage 2: {job.stage2_review_count}")
    if job.completed_batches is not None and job.total_batches is not None:
        lines.append(f"Завершено батчей: {job.completed_batches}/{job.total_batches}")
    if job.current_batch_index is not None and job.total_batches is not None:
        lines.append(f"Текущий батч: {job.current_batch_index}/{job.total_batches}")
    if job.failed_batch_index is not None:
        lines.append(f"Проблемный батч: {job.failed_batch_index}")
    return "\n".join(lines)


def build_result_message(job: ProcessingJob | None, *, language: str = "ru") -> str:
    """Return the current result-state message for the latest task."""
    if job is None:
        return (
            "No tasks have been created for this chat yet."
            if _lang(language) == "en"
            else "Для этого чата пока не создано ни одной задачи."
        )

    if job.stage1_sheet_exported or job.stage2_sheet_exported or job.results_sheet_exported:
        if _lang(language) == "en":
            lines = [
                "Latest screening export is ready.",
                f"Job ID: {job.job_id}",
                f"Current status: {job.status}",
            ]
            if job.stage1_candidate_count is not None:
                lines.append(f"Stage 1 candidates: {job.stage1_candidate_count}")
            if job.stage2_review_count is not None:
                lines.append(f"Stage 2 reviewed parcels: {job.stage2_review_count}")
            if job.stage1_total_parcel_count is not None:
                lines.append(f"Stage 1 lot/plans: {job.stage1_total_parcel_count}")
            return "\n".join(lines)

        lines = [
            "Последний экспорт анализа готов.",
            f"Job ID: {job.job_id}",
            f"Текущий статус: {job.status}",
        ]
        if job.stage1_candidate_count is not None:
            lines.append(f"Кандидатов этапа 1: {job.stage1_candidate_count}")
        if job.stage2_review_count is not None:
            lines.append(f"Проверено на этапе 2: {job.stage2_review_count}")
        if job.stage1_total_parcel_count is not None:
            lines.append(f"Лот/планов stage 1: {job.stage1_total_parcel_count}")
        return "\n".join(lines)

    if _lang(language) == "en":
        return "\n".join(
            [
                "The latest task is not finished yet.",
                f"Job ID: {job.job_id}",
                f"Current status: {job.status}",
            ]
        )

    return "\n".join(
        [
            "Последняя задача еще не завершена.",
            f"Job ID: {job.job_id}",
            f"Текущий статус: {job.status}",
        ]
    )


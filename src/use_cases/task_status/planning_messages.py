"""Messages that expose Stage 1 planning artifacts to the Telegram user."""
from __future__ import annotations

from src.domain.jobs import ProcessingJob


def build_chunk_cadastre_image_message(job: ProcessingJob, *, language: str = "ru") -> str:
    """Return a message that points the user to the selected chunk cadastral preview."""
    normalized = str(language or "ru").strip().lower()
    chunk_text = ", ".join(str(item) for item in job.selected_chunk_ids) or "-"
    if normalized == "en":
        lines = [
            "Selected chunk cadastral image is ready.",
            f"Job ID: {job.job_id}",
            f"Chunk: {chunk_text}",
        ]
        if job.source_image_link:
            lines.append(f"Cadastre image: {job.source_image_link}")
        return "\n".join(lines)

    lines = [
        "Картинка выбранного чанка с кадастровыми границами готова.",
        f"Job ID: {job.job_id}",
        f"Чанк: {chunk_text}",
    ]
    if job.source_image_link:
        lines.append(f"Картинка: {job.source_image_link}")
    return "\n".join(lines)


def build_stage1_planning_image_message(job: ProcessingJob, *, language: str = "ru") -> str:
    """Return a message that points the user to the Stage 1 chunk split preview."""
    normalized = str(language or "ru").strip().lower()
    if normalized == "en":
        lines = [
            "Stage 1 planning image is ready.",
            f"Job ID: {job.job_id}",
        ]
        if job.stage1_puzzle_fragment_count is not None:
            lines.append(f"Planned fragments: {job.stage1_puzzle_fragment_count}")
        if job.stage1_planning_image_link:
            lines.append(f"Planning image: {job.stage1_planning_image_link}")
        return "\n".join(lines)

    lines = [
        "Картинка разбиения чанка готова.",
        f"Job ID: {job.job_id}",
    ]
    if job.stage1_puzzle_fragment_count is not None:
        lines.append(f"Планируемых фрагментов: {job.stage1_puzzle_fragment_count}")
    if job.stage1_planning_image_link:
        lines.append(f"Картинка: {job.stage1_planning_image_link}")
    return "\n".join(lines)

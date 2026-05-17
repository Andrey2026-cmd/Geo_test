"""User-visible response builders for the early Geo-AI command flow."""
from __future__ import annotations

from src.domain.jobs import ProcessingJob


def build_start_message() -> str:
    """Return the onboarding text for the Telegram control channel."""
    return (
        "GeoProperty Scout QLD is connected.\n"
        "Use /new_task <suburb> to start a region screening task.\n"
        "Use /status to check the latest task.\n"
        "Use /result to inspect the latest result state.\n"
        "Use /help to see supported commands."
    )


def build_help_message() -> str:
    """Return the currently supported command set."""
    return (
        "Supported commands:\n"
        "/start - connection check\n"
        "/new_task <suburb> - create a Geo-AI screening task\n"
        "/status - show the latest task state\n"
        "/result - show the latest result state\n"
        "/help - show this help"
    )


def build_new_task_ack_message(job: ProcessingJob) -> str:
    """Return the first task acknowledgment sent after queuing."""
    requested = ", ".join(job.requested_regions)
    return (
        f"Task created.\n"
        f"Job ID: {job.job_id}\n"
        f"Requested region input: {requested}\n"
        f"Current status: {job.status}\n"
        "Next stage: official region resolution and confirmation."
    )


def build_status_message(job: ProcessingJob | None) -> str:
    """Return the status message for the latest task."""
    if job is None:
        return "No task found for this chat yet. Use /new_task <suburb> to start."
    requested = ", ".join(job.requested_regions)
    return (
        f"Latest task status:\n"
        f"Job ID: {job.job_id}\n"
        f"Status: {job.status}\n"
        f"Requested region input: {requested}\n"
        f"Updated at: {job.updated_at}"
    )


def build_result_message(job: ProcessingJob | None) -> str:
    """Return the current result-state message for the latest task."""
    if job is None:
        return "No task found for this chat yet. Use /new_task <suburb> to start."
    if job.status in {"completed", "partial"}:
        return (
            f"Latest task result is ready.\n"
            f"Job ID: {job.job_id}\n"
            f"Status: {job.status}\n"
            "Google Sheets and Google Drive export wiring is implemented in the next project step."
        )
    return (
        f"Latest task is not finished yet.\n"
        f"Job ID: {job.job_id}\n"
        f"Current status: {job.status}"
    )

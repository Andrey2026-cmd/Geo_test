"""Outbound messaging helpers for Geo-AI ingress orchestration."""
from __future__ import annotations

import logging

from src.domain.contracts.geo_ports import ClockPort, MessagingChannelPort, TaskStateRepositoryPort
from src.domain.jobs import ProcessingJob, TaskError

logger = logging.getLogger(__name__)


async def send_message_safely(
    *,
    messaging_channel: MessagingChannelPort,
    task_repository: TaskStateRepositoryPort,
    clock: ClockPort,
    chat_id: str,
    text: str,
    reply_markup: dict[str, object] | None = None,
    context: str,
    job: ProcessingJob | None = None,
) -> tuple[bool, ProcessingJob | None]:
    """Send a user-visible message without letting delivery errors kill the event flow."""
    try:
        await messaging_channel.send_message(chat_id, text, reply_markup=reply_markup)
        return True, job
    except Exception as exc:
        logger.error(
            "geo_outbound_delivery_failed",
            extra={
                "task": "geo_notification",
                "status": "failed",
                "context": context,
                "chat_id": chat_id,
                "error_summary": str(exc)[:200],
            },
        )
        if job is None:
            return False, None

        failed_job = job.model_copy(
            update={
                "errors": [
                    *job.errors,
                    TaskError(
                        code="telegram_delivery_failed",
                        message=str(exc),
                        stage=context,
                        recoverable=True,
                    ),
                ],
                "updated_at": clock.now_iso(),
            }
        )
        await task_repository.save_job(failed_job)
        return False, failed_job

"""Backend-owned ingress orchestration boundary for Geo-AI commands."""
from __future__ import annotations

import logging
import uuid

from src.domain.channel_identity import build_channel_identity
from src.domain.contracts.geo_ports import ClockPort, MessagingChannelPort, TaskStateRepositoryPort
from src.domain.jobs import ProcessingJob
from src.domain.pipeline_status import PipelineResult
from src.use_cases.geo_intake import parse_telegram_command
from src.use_cases.task_status import (
    build_help_message,
    build_new_task_ack_message,
    build_result_message,
    build_start_message,
    build_status_message,
)

logger = logging.getLogger(__name__)


class GeoIngressOrchestrator:
    """Handle normalized channel events without legacy assistant side effects."""

    def __init__(
        self,
        *,
        settings,
        messaging_channel: MessagingChannelPort,
        task_repository: TaskStateRepositoryPort,
        clock: ClockPort,
    ) -> None:
        self.settings = settings
        self.messaging_channel = messaging_channel
        self.task_repository = task_repository
        self.clock = clock

    async def handle_normalized_message(self, normalized: dict) -> PipelineResult:
        """Accept a normalized Telegram event and route it into the Geo-AI command flow."""
        channel = str(normalized.get("channel") or "").strip().lower()
        text = str(normalized.get("text") or "").strip()
        event_identity = str(normalized.get("event_identity") or "").strip()

        logger.info(
            "geo_ingress_received",
            extra={
                "channel": channel,
                "event_identity": event_identity,
                "has_text": bool(text),
                "task": "geo_intake",
                "status": "accepted",
            },
        )

        if channel != "telegram":
            logger.warning(
                "geo_ingress_unsupported_channel",
                extra={"channel": channel, "task": "geo_intake", "status": "ignored"},
            )
            return PipelineResult(status="degraded", reply_text="Unsupported channel")

        if not text:
            return PipelineResult(status="degraded", reply_text="Only text commands are supported at this stage")

        identity = build_channel_identity(normalized)
        command = parse_telegram_command(text)

        if command.kind == "start":
            await self.messaging_channel.send_message(identity.conversation_identity, build_start_message())
            return PipelineResult(status="success", reply_text="Start message sent")
        if command.kind == "help":
            await self.messaging_channel.send_message(identity.conversation_identity, build_help_message())
            return PipelineResult(status="success", reply_text="Help message sent")
        if command.kind == "status":
            latest_job = await self.task_repository.find_latest_job_for_chat(identity.conversation_identity)
            await self.messaging_channel.send_message(identity.conversation_identity, build_status_message(latest_job))
            return PipelineResult(status="success", reply_text="Status message sent")
        if command.kind == "result":
            latest_job = await self.task_repository.find_latest_job_for_chat(identity.conversation_identity)
            await self.messaging_channel.send_message(identity.conversation_identity, build_result_message(latest_job))
            return PipelineResult(status="success", reply_text="Result message sent")
        if command.kind == "unsupported":
            await self.messaging_channel.send_message(
                identity.conversation_identity,
                "Unsupported command. Use /help to see the available commands.",
            )
            return PipelineResult(status="degraded", reply_text="Unsupported command")

        region_query = str(command.region_query or "").strip()
        if not region_query:
            await self.messaging_channel.send_message(
                identity.conversation_identity,
                "Use /new_task <suburb>. Example: /new_task Carrara",
            )
            return PipelineResult(status="degraded", reply_text="Region input required")

        now_iso = self.clock.now_iso()
        job = ProcessingJob(
            job_id=f"geo-{uuid.uuid4().hex[:12]}",
            chat_id=identity.conversation_identity,
            status="queued",
            raw_user_input=text,
            requested_regions=[region_query],
            created_at=now_iso,
            updated_at=now_iso,
        )
        await self.task_repository.save_job(job)
        await self.messaging_channel.send_message(identity.conversation_identity, build_new_task_ack_message(job))
        return PipelineResult(status="success", reply_text="Task created")

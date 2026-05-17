"""Backend-owned ingress orchestration boundary for Geo-AI commands."""
from __future__ import annotations

import logging

from src.domain.pipeline_status import PipelineResult

logger = logging.getLogger(__name__)


class GeoIngressOrchestrator:
    """Handle normalized channel events without legacy assistant side effects."""

    def __init__(self, settings) -> None:
        self.settings = settings

    async def handle_normalized_message(self, normalized: dict) -> PipelineResult:
        """Accept a normalized Telegram event and route it into the Geo-AI command flow.

        This first cleanup-stage implementation intentionally accepts the event
        without invoking any removed assistant runtime. Geo-specific intake,
        region resolution, and task creation are wired in the following Quork 1 steps.
        """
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

        return PipelineResult(status="success", reply_text="Geo-AI command accepted")

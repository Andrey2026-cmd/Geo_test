"""Pub/Sub publishing orchestration helpers."""
from __future__ import annotations

import logging

from src.settings import load_settings
from src.services.pubsub.payload_builder import build_normalized_pubsub_message
from src.services.pubsub.publisher_client import publisher_client

logger = logging.getLogger(__name__)


def publish_normalized_update(
    normalized: dict[str, object],
    *,
    topic: str | None = None,
    project_id: str | None = None,
) -> str:
    """Publish one normalized ingress event to the configured Pub/Sub topic."""

    settings = load_settings()
    data_bytes, source = build_normalized_pubsub_message(normalized)

    publisher = publisher_client()
    topic_name = topic or settings.pubsub_topic_name
    project = project_id or settings.gcp_project_id
    topic_path = publisher.topic_path(project, topic_name)

    future = publisher.publish(topic_path, data=data_bytes, source=source)
    message_id = future.result()
    logger.info("PUBSUB_PUBLISHED", extra={"topic": topic_path, "pubsub_message_id": message_id, "status": "ok", "task": "dialog_reply"})
    return message_id

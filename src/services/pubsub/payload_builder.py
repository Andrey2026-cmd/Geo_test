"""Payload validation and serialization helpers for Pub/Sub publishing."""
from __future__ import annotations

import json
from typing import Any

from src.domain.channel_identity import build_channel_identity
from src.entrypoints.pubsub_payloads import PubSubNormalizedPayload


def build_normalized_pubsub_message(normalized: dict[str, object]) -> tuple[bytes, str]:
    """Validate one normalized ingress payload and return publish-ready message parts."""
    validated_payload = PubSubNormalizedPayload.model_validate(normalized)
    normalized_payload = validated_payload.model_dump(exclude_none=True)
    data_bytes = json.dumps(normalized_payload, ensure_ascii=False).encode("utf-8")
    identity = build_channel_identity(normalized_payload)
    source = identity.ingress_source("webhook")
    return data_bytes, source

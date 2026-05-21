"""Idempotency-key normalization policies for ingress events."""
from __future__ import annotations

import re


def normalize_idempotency_key_parts(channel: object, event_identity: object) -> tuple[str, str]:
    """Normalize event identity parts into a path-safe Firestore document key."""
    normalized_channel = str(channel).strip().lower() if channel is not None else ""
    normalized_event_identity = str(event_identity).strip() if event_identity is not None else ""

    if not normalized_channel:
        raise ValueError("Invalid idempotency channel")
    if not normalized_event_identity:
        raise ValueError("Invalid idempotency event_identity")
    if "none" in (normalized_channel.lower(), normalized_event_identity.lower()):
        raise ValueError("Idempotency key must not contain None")

    normalized_event_identity = re.sub(r"[\\/]+", "_", normalized_event_identity)
    return normalized_channel, normalized_event_identity

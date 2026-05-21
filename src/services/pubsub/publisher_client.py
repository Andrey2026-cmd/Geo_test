"""Pub/Sub publisher client helpers."""
from __future__ import annotations

from functools import lru_cache

from google.cloud import pubsub_v1


@lru_cache()
def publisher_client() -> pubsub_v1.PublisherClient:
    """Return the cached Pub/Sub publisher client."""
    return pubsub_v1.PublisherClient()

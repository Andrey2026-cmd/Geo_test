"""Stable non-reversible hashing helpers for logs."""
from __future__ import annotations

import hashlib


def hash_chat_id(chat_id: object | None) -> str | None:
    """Return a stable, non-reversible chat id hash for logs."""
    if chat_id is None:
        return None
    normalized = str(chat_id).strip()
    if not normalized:
        return None
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return digest[:12]

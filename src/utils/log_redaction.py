"""Compatibility facade for log redaction helpers."""
from __future__ import annotations

from src.utils.logging_redaction_policy import RedactingLogFilter, install_redaction_logging_policy
from src.utils.redaction_support import redact, redact_structure
from src.utils.stable_hashing import hash_chat_id

__all__ = [
    "RedactingLogFilter",
    "hash_chat_id",
    "install_redaction_logging_policy",
    "redact",
    "redact_structure",
]

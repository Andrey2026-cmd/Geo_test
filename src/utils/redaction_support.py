"""Core text and structure redaction helpers."""
from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from typing import Any

MASK = "***"

BOT_TOKEN_PATTERN = re.compile(r"/bot[^/\s]+")
BOT_API_PATTERN = re.compile(r"(bot)[0-9]{6,}:[A-Za-z0-9_-]{10,}", re.IGNORECASE)
AUTH_BEARER_PATTERN = re.compile(r"(Authorization\s*:\s*Bearer\s+)[^\s,;]+", re.IGNORECASE)
BEARER_PATTERN = re.compile(r"(\bBearer\s+)[A-Za-z0-9._~+\-/]+=*", re.IGNORECASE)
JWT_PATTERN = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
GENERIC_TOKEN_PATTERN = re.compile(
    r"(?P<prefix>\b(?:token|access_token|refresh_token|id_token|api[_-]?key|client[_-]?secret|secret|password|webhook[_-]?secret|session[_-]?id)\b\s*[=:]\s*)(?P<secret>[^\s,;]+)",
    re.IGNORECASE,
)

SENSITIVE_KEYWORDS = (
    "authorization",
    "token",
    "secret",
    "password",
    "api_key",
    "apikey",
    "client_secret",
    "private_key",
    "service_account",
    "session",
    "cookie",
)

PII_FIELD_NAMES = {
    "email",
    "phone",
    "firstname",
    "lastname",
    "full_name",
    "first_name",
    "last_name",
    "address",
}

SECRET_ENV_KEYS = (
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_WEBHOOK_SECRET",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "GOOGLE_OAUTH_CLIENT_ID",
    "GOOGLE_OAUTH_CLIENT_SECRET",
    "GOOGLE_OAUTH_REFRESH_TOKEN",
    "GOOGLE_DRIVE_FOLDER_ID",
    "GOOGLE_SHEETS_SPREADSHEET_ID",
    "GOOGLE_DRIVE_OUTPUT_FOLDER_ID",
    "GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID",
)


def looks_sensitive_key(key: object) -> bool:
    """Return True when one field name should be treated as secret-like."""
    normalized = str(key or "").strip().lower().replace("-", "_")
    return any(word in normalized for word in SENSITIVE_KEYWORDS)


def redact(text: object) -> str:
    """Redact sensitive fragments from arbitrary text."""
    value = "" if text is None else str(text)
    value = BOT_TOKEN_PATTERN.sub("/bot***", value)
    value = BOT_API_PATTERN.sub(r"\1***", value)
    value = AUTH_BEARER_PATTERN.sub(r"\1***", value)
    value = BEARER_PATTERN.sub(r"\1***", value)
    value = JWT_PATTERN.sub(MASK, value)
    value = GENERIC_TOKEN_PATTERN.sub(lambda match: f"{match.group('prefix')}{MASK}", value)

    for env_name in SECRET_ENV_KEYS:
        secret = os.getenv(env_name)
        if secret:
            value = value.replace(secret, MASK)
    return value


def redact_structure(value: Any, *, key_hint: str | None = None) -> Any:
    """Recursively redact potentially sensitive values while preserving structure."""
    if value is None:
        return None

    if isinstance(value, Mapping):
        sanitized: dict[Any, Any] = {}
        for item_key, item_value in value.items():
            if looks_sensitive_key(item_key):
                sanitized[item_key] = MASK
            elif str(item_key).strip().lower() in PII_FIELD_NAMES:
                sanitized[item_key] = MASK
            else:
                sanitized[item_key] = redact_structure(item_value, key_hint=str(item_key))
        return sanitized

    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [redact_structure(item, key_hint=key_hint) for item in value]

    if looks_sensitive_key(key_hint) or str(key_hint or "").strip().lower() in PII_FIELD_NAMES:
        return MASK

    if isinstance(value, (str, bytes, bytearray)):
        text = value.decode("utf-8", errors="replace") if isinstance(value, (bytes, bytearray)) else value
        return redact(text)

    if isinstance(value, (bool, int, float)):
        return value

    return redact(value)

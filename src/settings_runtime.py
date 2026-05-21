"""Runtime-side helpers used by application settings bootstrap."""
from __future__ import annotations

import logging
import os

from .utils.logging_redaction_policy import RedactingLogFilter, install_redaction_logging_policy


def normalize_env_string(value: object) -> object:
    """Trim surrounding whitespace and line breaks from env-provided strings."""
    if isinstance(value, str):
        return value.strip()
    return value


def should_skip_dotenv() -> bool:
    """Skip .env loading for pytest/test environment isolation."""
    environment = (os.getenv("ENVIRONMENT") or os.getenv("APP_ENV") or os.getenv("ENV") or "").strip().lower()
    return environment == "test" or "PYTEST_CURRENT_TEST" in os.environ


def is_dev_mode(*, environment: str, debug_flag: str) -> bool:
    """Return True when debug-level dependency logs are acceptable."""
    normalized_environment = (environment or "").strip().lower()
    if normalized_environment in {"dev", "local", "development"}:
        return True

    normalized_debug_flag = (debug_flag or "").strip().lower()
    return normalized_debug_flag in {"1", "true", "yes", "on"}


def is_production_like_environment(environment: str) -> bool:
    """Return True when the environment should be treated as production-like."""
    normalized = (environment or "").strip().lower()
    return normalized in {"prod", "production", "staging", "stage", "preprod", "preproduction"}


def configure_dependency_log_levels(*, environment: str, debug_flag: str, log_level: str) -> None:
    """Prevent sensitive data leakage from verbose third-party loggers."""
    dependency_level_name = log_level.upper() if is_dev_mode(environment=environment, debug_flag=debug_flag) else "WARNING"
    dependency_level = getattr(logging, dependency_level_name, logging.WARNING)
    logging.getLogger("httpx").setLevel(dependency_level)
    logging.getLogger("httpcore").setLevel(dependency_level)


def ensure_redaction_logging_enforced() -> None:
    """
    Ensure redaction policy is applied to the root pipeline and to any handlers
    that may have been attached after the first settings load.
    """
    install_redaction_logging_policy()

    root_logger = logging.getLogger()
    if not any(isinstance(flt, RedactingLogFilter) for flt in root_logger.filters):
        root_logger.addFilter(RedactingLogFilter())

    for handler in root_logger.handlers:
        if not any(isinstance(flt, RedactingLogFilter) for flt in handler.filters):
            handler.addFilter(RedactingLogFilter())

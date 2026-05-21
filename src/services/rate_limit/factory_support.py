"""Support helpers for rate limiter factory composition."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from google.api_core.exceptions import GoogleAPIError

from .contracts import RateLimitDecision, RateLimiter

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class UnavailableRateLimiter:
    """Synthetic limiter used when the configured backend is unavailable."""

    reason: str

    def allow(self, key: str) -> RateLimitDecision:
        """Return a backend-error decision for all requests."""
        return RateLimitDecision(status="backend_error", reason=self.reason)


class FailModeRateLimiter:
    """Wrapper that converts backend exceptions into explicit backend-error decisions."""

    def __init__(self, *, limiter: RateLimiter, fail_mode: str = "closed") -> None:
        normalized = (fail_mode or "closed").strip().lower()
        if normalized not in {"open", "closed"}:
            raise ValueError("rate_limit_fail_mode must be one of: open, closed")
        self._limiter = limiter
        self._fail_mode = normalized

    def allow(self, key: str) -> RateLimitDecision:
        """Forward one decision request while guarding backend failures."""
        try:
            return self._limiter.allow(key)
        except GoogleAPIError:
            logger.error("RATE_LIMIT_BACKEND_FAILURE", extra={"rate_key": key, "fail_mode": self._fail_mode})
            return RateLimitDecision(status="backend_error", reason="rate_limiter_backend_failure")
        except Exception:
            logger.exception("RATE_LIMIT_BACKEND_FAILURE", extra={"rate_key": key, "fail_mode": self._fail_mode})
            return RateLimitDecision(status="backend_error", reason="rate_limiter_backend_failure")

import time

from src.services.rate_limit import FailModeRateLimiter, InMemoryRateLimiter, create_rate_limiter
from src.services.rate_limit.contracts import RateLimitDecision


def test_rate_limiter_allows_until_limit_then_blocks():
    limiter = InMemoryRateLimiter(max_events=2, window_seconds=60)

    assert limiter.allow("lead-1").status == "allowed"
    assert limiter.allow("lead-1").status == "allowed"
    denied = limiter.allow("lead-1")

    assert denied.status == "denied_limit_exceeded"
    assert denied.remaining == 0
    assert denied.retry_after_seconds is not None


def test_rate_limiter_window_resets_after_expiry():
    limiter = InMemoryRateLimiter(max_events=1, window_seconds=1)

    assert limiter.allow("lead-2").status == "allowed"


def test_fail_mode_rate_limiter_returns_backend_error_on_unexpected_failure():
    class _BrokenLimiter:
        def allow(self, _key: str) -> RateLimitDecision:
            raise RuntimeError("boom")

    limiter = FailModeRateLimiter(limiter=_BrokenLimiter(), fail_mode="closed")

    decision = limiter.allow("lead-3")

    assert decision.status == "backend_error"
    assert decision.reason == "rate_limiter_backend_failure"


def test_create_rate_limiter_uses_inmemory_backend_when_distribution_disabled():
    class _Settings:
        rate_limit_max_events = 2
        rate_limit_window_seconds = 30
        rate_limit_collection = "test-rate-limit"
        enable_distributed_rate_limit = False
        rate_limit_backend = "firestore"
        rate_limit_fail_mode = "closed"

    limiter = create_rate_limiter(_Settings())

    assert limiter.allow("lead-4").status == "allowed"
    assert limiter.allow("lead-4").status == "allowed"
    assert limiter.allow("lead-4").status == "denied_limit_exceeded"

    time.sleep(1.05)

    assert limiter.allow("lead-2").status == "allowed"

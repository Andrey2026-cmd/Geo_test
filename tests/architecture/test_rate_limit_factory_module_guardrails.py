from pathlib import Path


def test_rate_limit_factory_stays_a_composition_root() -> None:
    content = Path("src/services/rate_limit/factory.py").read_text(encoding="utf-8")

    assert "class FailModeRateLimiter" not in content
    assert "class _UnavailableRateLimiter" not in content

from pathlib import Path


def test_timezone_resolver_keeps_reference_data_in_support_module() -> None:
    content = Path("src/services/timezone/resolver.py").read_text(encoding="utf-8")

    assert "CITY_COUNTRY_TIMEZONE_REGISTRY" not in content
    assert "COUNTRY_ALIASES" not in content
    assert "CITY_ALIASES" not in content

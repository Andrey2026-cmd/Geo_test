from src.services.timezone.models import TimezoneResolutionInput
from src.services.timezone.resolver import DeterministicTimezoneResolver


def test_timezone_resolver_accepts_explicit_iana_timezone() -> None:
    resolver = DeterministicTimezoneResolver()

    result = resolver.resolve(TimezoneResolutionInput(city=None, country=None, timezone="Europe/Berlin"))

    assert result.resolved is True
    assert result.timezone == "Europe/Berlin"
    assert result.source == "user_explicit"


def test_timezone_resolver_resolves_known_city_country_pair() -> None:
    resolver = DeterministicTimezoneResolver()

    result = resolver.resolve(TimezoneResolutionInput(city="New York", country="USA"))

    assert result.resolved is True
    assert result.timezone == "America/New_York"
    assert result.normalized_city == "new york"
    assert result.normalized_country == "united states"


def test_timezone_resolver_reports_city_only_unknown_when_not_in_registry() -> None:
    resolver = DeterministicTimezoneResolver()

    result = resolver.resolve(TimezoneResolutionInput(city="Springfield", country=None))

    assert result.resolved is False
    assert result.reason == "city_only_ambiguous_or_unknown"


def test_timezone_resolver_reports_insufficient_location_data() -> None:
    resolver = DeterministicTimezoneResolver()

    result = resolver.resolve(TimezoneResolutionInput(city=None, country=None))

    assert result.resolved is False
    assert result.reason == "insufficient_location_data"

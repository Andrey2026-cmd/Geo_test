from __future__ import annotations

from .models import TimezoneResolutionInput, TimezoneResolutionResult
from .resolver_support import (
    is_valid_iana_timezone,
    normalize_city,
    normalize_country,
    normalize_token,
    resolve_timezone_from_city_country,
    resolve_unique_timezone_from_city,
)


class DeterministicTimezoneResolver:
    """Pure resolver for city/country -> timezone with strict deterministic policy."""

    def resolve(self, resolution_input: TimezoneResolutionInput) -> TimezoneResolutionResult:
        explicit_timezone = normalize_token(resolution_input.timezone)
        if explicit_timezone and is_valid_iana_timezone(resolution_input.timezone):
            return TimezoneResolutionResult(
                resolved=True,
                timezone=str(resolution_input.timezone).strip(),
                source="user_explicit",
                confidence=1.0,
                reason="explicit_timezone_accepted",
            )

        normalized_city = normalize_city(resolution_input.city)
        normalized_country = normalize_country(resolution_input.country)

        if normalized_city and normalized_country:
            return self._resolve_city_and_country(normalized_city=normalized_city, normalized_country=normalized_country)

        if normalized_city and not normalized_country:
            return self._resolve_city_only(normalized_city=normalized_city)

        return TimezoneResolutionResult(
            resolved=False,
            timezone=None,
            source="unknown",
            confidence=None,
            reason="insufficient_location_data",
            normalized_city=normalized_city,
            normalized_country=normalized_country,
        )

    def _resolve_city_and_country(self, *, normalized_city: str, normalized_country: str) -> TimezoneResolutionResult:
        """Resolve timezone from one normalized city/country pair."""
        timezone_name = resolve_timezone_from_city_country(normalized_city, normalized_country)
        if timezone_name:
            return TimezoneResolutionResult(
                resolved=True,
                timezone=timezone_name,
                source="backend_resolved_from_city_country",
                confidence=1.0,
                reason="resolved_from_city_country",
                normalized_city=normalized_city,
                normalized_country=normalized_country,
            )
        return TimezoneResolutionResult(
            resolved=False,
            timezone=None,
            source="unknown",
            confidence=None,
            reason="city_country_not_found_or_ambiguous",
            normalized_city=normalized_city,
            normalized_country=normalized_country,
        )

    def _resolve_city_only(self, *, normalized_city: str) -> TimezoneResolutionResult:
        """Resolve timezone from one normalized city only when it is unambiguous."""
        timezone_name = resolve_unique_timezone_from_city(normalized_city)
        if timezone_name:
            return TimezoneResolutionResult(
                resolved=True,
                timezone=timezone_name,
                source="backend_resolved_from_city_only",
                confidence=1.0,
                reason="resolved_from_unique_city",
                normalized_city=normalized_city,
                normalized_country=None,
            )
        return TimezoneResolutionResult(
            resolved=False,
            timezone=None,
            source="unknown",
            confidence=None,
            reason="city_only_ambiguous_or_unknown",
            normalized_city=normalized_city,
            normalized_country=None,
        )

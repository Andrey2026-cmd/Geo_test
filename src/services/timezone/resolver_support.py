from __future__ import annotations

import unicodedata
from typing import Optional
from zoneinfo import ZoneInfo

COUNTRY_ALIASES: dict[str, str] = {
    "usa": "united states",
    "us": "united states",
    "u.s.": "united states",
    "u.s.a.": "united states",
    "uk": "united kingdom",
    "uae": "united arab emirates",
    "СЂРѕСЃСЃРёСЏ": "russia",
    "СЂС„": "russia",
    "РєР°Р·Р°С…СЃС‚Р°РЅ": "kazakhstan",
    "РіРµСЂРјР°РЅРёСЏ": "germany",
    "СЃС€Р°": "united states",
    "РІРµР»РёРєРѕР±СЂРёС‚Р°РЅРёСЏ": "united kingdom",
}

CITY_ALIASES: dict[str, str] = {
    "РјРѕСЃРєРІР°": "moscow",
    "Р°Р»РјР°С‚С‹": "almaty",
    "Р±РµСЂР»РёРЅ": "berlin",
    "РЅСЊСЋ Р№РѕСЂРє": "new york",
    "РЅСЊСЋ-Р№РѕСЂРє": "new york",
    "Р»РѕРЅРґРѕРЅ": "london",
    "РїР°СЂРёР¶": "paris",
}

CITY_COUNTRY_TIMEZONE_REGISTRY: dict[tuple[str, str], str] = {
    ("moscow", "russia"): "Europe/Moscow",
    ("almaty", "kazakhstan"): "Asia/Almaty",
    ("new york", "united states"): "America/New_York",
    ("los angeles", "united states"): "America/Los_Angeles",
    ("chicago", "united states"): "America/Chicago",
    ("miami", "united states"): "America/New_York",
    ("london", "united kingdom"): "Europe/London",
    ("berlin", "germany"): "Europe/Berlin",
    ("paris", "france"): "Europe/Paris",
    ("madrid", "spain"): "Europe/Madrid",
    ("rome", "italy"): "Europe/Rome",
    ("lisbon", "portugal"): "Europe/Lisbon",
    ("warsaw", "poland"): "Europe/Warsaw",
    ("kyiv", "ukraine"): "Europe/Kyiv",
    ("kiev", "ukraine"): "Europe/Kyiv",
    ("istanbul", "turkey"): "Europe/Istanbul",
    ("dubai", "united arab emirates"): "Asia/Dubai",
    ("riyadh", "saudi arabia"): "Asia/Riyadh",
    ("doha", "qatar"): "Asia/Qatar",
    ("delhi", "india"): "Asia/Kolkata",
    ("mumbai", "india"): "Asia/Kolkata",
    ("bangalore", "india"): "Asia/Kolkata",
    ("bengaluru", "india"): "Asia/Kolkata",
    ("singapore", "singapore"): "Asia/Singapore",
    ("tokyo", "japan"): "Asia/Tokyo",
    ("seoul", "south korea"): "Asia/Seoul",
    ("sydney", "australia"): "Australia/Sydney",
    ("melbourne", "australia"): "Australia/Melbourne",
    ("toronto", "canada"): "America/Toronto",
    ("vancouver", "canada"): "America/Vancouver",
    ("mexico city", "mexico"): "America/Mexico_City",
    ("sao paulo", "brazil"): "America/Sao_Paulo",
    ("rio de janeiro", "brazil"): "America/Sao_Paulo",
    ("buenos aires", "argentina"): "America/Argentina/Buenos_Aires",
    ("johannesburg", "south africa"): "Africa/Johannesburg",
    ("cairo", "egypt"): "Africa/Cairo",
    ("lagos", "nigeria"): "Africa/Lagos",
}


def normalize_token(value: Optional[str]) -> Optional[str]:
    """Normalize one user-provided location token into a comparable form."""
    if not isinstance(value, str):
        return None
    compact = " ".join(value.strip().split())
    if not compact:
        return None
    return unicodedata.normalize("NFKC", compact).casefold()


def normalize_city(city: Optional[str]) -> Optional[str]:
    """Normalize one city name and apply known aliases."""
    normalized = normalize_token(city)
    if not normalized:
        return None
    return CITY_ALIASES.get(normalized, normalized)


def normalize_country(country: Optional[str]) -> Optional[str]:
    """Normalize one country name and apply known aliases."""
    normalized = normalize_token(country)
    if not normalized:
        return None
    return COUNTRY_ALIASES.get(normalized, normalized)


def is_valid_iana_timezone(value: Optional[str]) -> bool:
    """Return True when the provided timezone is a valid IANA name."""
    if not isinstance(value, str):
        return False
    candidate = value.strip()
    if "/" not in candidate:
        return False
    try:
        ZoneInfo(candidate)
    except Exception:
        return False
    return True


def resolve_timezone_from_city_country(city: str, country: str) -> str | None:
    """Resolve one exact normalized city/country pair to a timezone."""
    return CITY_COUNTRY_TIMEZONE_REGISTRY.get((city, country))


def resolve_unique_timezone_from_city(city: str) -> str | None:
    """Resolve one normalized city only when it maps to a unique timezone."""
    city_timezones = {
        timezone_name
        for (city_name, _country_name), timezone_name in CITY_COUNTRY_TIMEZONE_REGISTRY.items()
        if city_name == city
    }
    if len(city_timezones) == 1:
        return next(iter(city_timezones))
    return None

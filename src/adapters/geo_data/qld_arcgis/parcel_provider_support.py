"""Mapping and address-enrichment helpers for ArcGIS parcel features."""
from __future__ import annotations

from typing import Any

from src.domain.geo import Coordinate, ParcelGeometry

PARCEL_OUT_FIELDS = (
    "lot,plan,lotplan,tenure,lot_area,feat_name,alias_name,acc_code,"
    "cover_typ,parcel_typ,locality,shire_name,objectid"
)


def build_locality_where_clauses(locality_name: str) -> tuple[str, str]:
    """Build ordered fallback where-clauses for ArcGIS parcel locality lookups."""
    escaped_locality = locality_name.replace("'", "''")
    return (
        f"locality = '{escaped_locality}'",
        f"locality LIKE '{escaped_locality}%'",
    )


def build_global_lookup_where_clauses(query: str) -> tuple[str, ...]:
    """Build ordered fallback where-clauses for global parcel lookup queries."""
    normalized = " ".join(str(query or "").strip().split())
    if not normalized:
        return tuple()

    escaped = normalized.replace("'", "''")
    compact = "".join(part for part in escaped.split())
    clauses: list[str] = []

    if normalized.isdigit():
        clauses.append(f"objectid = {int(normalized)}")

    clauses.append(f"lotplan = '{compact}'")
    clauses.append(f"feat_name = '{escaped}'")
    clauses.append(f"alias_name = '{escaped}'")
    clauses.append(f"locality = '{escaped}'")
    clauses.append(f"lotplan LIKE '{compact}%'")
    clauses.append(f"feat_name LIKE '{escaped}%'")
    clauses.append(f"alias_name LIKE '{escaped}%'")
    clauses.append(f"locality LIKE '{escaped}%'")
    return tuple(dict.fromkeys(clauses))


def map_parcel_geometry(geometry: dict[str, Any]) -> ParcelGeometry:
    """Map one ArcGIS polygon geometry into the parcel domain geometry."""
    rings = geometry.get("rings")
    if not isinstance(rings, list) or not rings:
        raise ValueError("qld_arcgis_parcel_geometry_missing_rings")

    mapped_rings: list[list[Coordinate]] = []
    longitudes: list[float] = []
    latitudes: list[float] = []
    for ring in rings:
        if not isinstance(ring, list) or not ring:
            continue
        mapped_ring: list[Coordinate] = []
        for point in ring:
            if not isinstance(point, list) or len(point) < 2:
                continue
            coordinate = Coordinate(longitude=float(point[0]), latitude=float(point[1]))
            mapped_ring.append(coordinate)
            longitudes.append(coordinate.longitude)
            latitudes.append(coordinate.latitude)
        if mapped_ring:
            mapped_rings.append(mapped_ring)

    if not mapped_rings or not longitudes or not latitudes:
        raise ValueError("qld_arcgis_parcel_geometry_invalid")

    centroid = Coordinate(
        longitude=(min(longitudes) + max(longitudes)) / 2,
        latitude=(min(latitudes) + max(latitudes)) / 2,
    )
    return ParcelGeometry(
        geometry_type="polygon",
        rings=mapped_rings,
        centroid=centroid,
        source_crs="EPSG:4326",
    )


def build_address_text(attributes: dict[str, Any]) -> str:
    """Build the best available human-readable address from ArcGIS attributes."""
    feat_name = first_non_empty_string(attributes, "feat_name")
    alias_name = first_non_empty_string(attributes, "alias_name")
    locality = first_non_empty_string(attributes, "locality")
    lotplan = first_non_empty_string(attributes, "lotplan")
    if feat_name and locality:
        return f"{feat_name}, {locality}"
    if alias_name and locality:
        return f"{alias_name}, {locality}"
    if feat_name:
        return feat_name
    if alias_name:
        return alias_name
    if lotplan and locality:
        return f"Lot/Plan {lotplan}, {locality}"
    if lotplan:
        return f"Lot/Plan {lotplan}"
    if locality:
        return locality
    return "Address unavailable"


def build_region_name(attributes: dict[str, Any]) -> str:
    """Return the best available locality/region label for parcel export and prompts."""
    locality = first_non_empty_string(attributes, "locality", "shire_name")
    if locality:
        return locality
    address_text = build_address_text(attributes)
    if "," in address_text:
        return address_text.rsplit(",", 1)[-1].strip() or "Unknown region"
    return "Unknown region"


def first_non_empty_string(attributes: dict[str, Any], *keys: str) -> str | None:
    """Return the first non-empty string value from the given ArcGIS attribute keys."""
    for key in keys:
        value = str(attributes.get(key) or "").strip()
        if value:
            return value
    return None


def extract_payload_features(payload: object) -> list[dict[str, Any]]:
    """Extract ArcGIS features or raise on provider-declared query errors."""
    if not isinstance(payload, dict):
        return []
    error = payload.get("error")
    if isinstance(error, dict):
        code = error.get("code")
        message = str(error.get("message") or "ArcGIS query failed").strip()
        raise ValueError(f"qld_arcgis_parcel_query_failed: {code} {message}".strip())
    features = payload.get("features")
    if not isinstance(features, list):
        return []
    return [feature for feature in features if isinstance(feature, dict)]

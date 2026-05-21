"""Preview fragment selection policy."""
from __future__ import annotations

from src.domain.geo import MapFragment


def select_preview_fragment(fragments: list[MapFragment]) -> MapFragment | None:
    """Select the best customer-visible preview fragment from the planned set."""
    if not fragments:
        return None

    def _score(fragment: MapFragment) -> tuple[int, int, float, str]:
        bbox_area = (fragment.bbox_max.longitude - fragment.bbox_min.longitude) * (
            fragment.bbox_max.latitude - fragment.bbox_min.latitude
        )
        return (
            -len(fragment.analysis_parcel_ids),
            len(fragment.deferred_parcel_ids),
            bbox_area,
            fragment.fragment_id,
        )

    return min(fragments, key=_score)

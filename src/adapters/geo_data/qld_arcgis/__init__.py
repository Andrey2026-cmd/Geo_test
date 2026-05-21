"""Queensland ArcGIS adapters."""

from .parcel_provider import QldArcgisParcelProvider
from .region_resolver import QldArcgisRegionResolver

__all__ = ["QldArcgisParcelProvider", "QldArcgisRegionResolver"]

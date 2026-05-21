"""In-memory repository for persistent region chunk maps."""
from __future__ import annotations

from src.domain.geo import RegionChunkMap


class InMemoryRegionChunkMapRepository:
    """Keep backend-owned region chunk maps in process memory."""

    def __init__(self) -> None:
        self._chunk_maps: dict[str, RegionChunkMap] = {}

    async def save_chunk_map(self, chunk_map: RegionChunkMap) -> None:
        """Persist one canonical chunk map by region id."""
        self._chunk_maps[chunk_map.region_id] = chunk_map

    async def get_chunk_map(self, region_id: str) -> RegionChunkMap | None:
        """Load a persisted chunk map by region id."""
        return self._chunk_maps.get(region_id)

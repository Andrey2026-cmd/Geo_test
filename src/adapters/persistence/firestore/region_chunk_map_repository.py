"""Firestore-backed repository for persistent region chunk maps."""
from __future__ import annotations

from src.adapters.database.firestore.firestore_async_executor import run_blocking
from src.adapters.database.firestore.storage_primitives import explicit_replace_document, get_document
from src.domain.geo import RegionChunkMap

_DEFAULT_COLLECTION = "geo_region_chunk_maps"


class FirestoreRegionChunkMapRepository:
    """Persist canonical chunk maps keyed by official region id."""

    def __init__(self, *, collection: str = _DEFAULT_COLLECTION) -> None:
        self._collection = collection

    async def save_chunk_map(self, chunk_map: RegionChunkMap) -> None:
        """Persist one canonical chunk map document."""
        await run_blocking(
            explicit_replace_document,
            self._collection,
            chunk_map.region_id,
            chunk_map.model_dump(exclude_none=True),
        )

    async def get_chunk_map(self, region_id: str) -> RegionChunkMap | None:
        """Load a canonical chunk map by official region id."""
        payload = await run_blocking(get_document, self._collection, region_id)
        if payload is None:
            return None
        return RegionChunkMap.model_validate(payload)

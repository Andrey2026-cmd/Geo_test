from io import BytesIO

import pytest

PILImage = pytest.importorskip("PIL.Image")

from src.adapters.geo_data.chunk_map import PillowChunkMapRenderer
from src.domain.geo import CadastralParcel, Coordinate, ParcelGeometry, RegionChunk, RegionChunkMap
from src.domain.imagery import ImageryFrame


async def _render() -> bytes:
    renderer = PillowChunkMapRenderer()
    image = PILImage.new("RGB", (400, 300), color="#A3A3A3")
    output = BytesIO()
    image.save(output, format="JPEG")
    parcels = {
        "parcel-1": CadastralParcel(
            parcel_id="parcel-1",
            lot_plan="1RP1",
            address_text="12 Example Street",
            region_id="LOC123",
            geometry=ParcelGeometry(
                geometry_type="polygon",
                rings=[[
                    Coordinate(longitude=153.3605, latitude=-28.0105),
                    Coordinate(longitude=153.3620, latitude=-28.0105),
                    Coordinate(longitude=153.3620, latitude=-28.0120),
                    Coordinate(longitude=153.3605, latitude=-28.0120),
                ]],
                centroid=Coordinate(longitude=153.36125, latitude=-28.01125),
                source_crs="EPSG:4326",
            ),
            source="test",
        ),
        "parcel-2": CadastralParcel(
            parcel_id="parcel-2",
            lot_plan="2RP1",
            address_text="14 Example Street",
            region_id="LOC123",
            geometry=ParcelGeometry(
                geometry_type="polygon",
                rings=[[
                    Coordinate(longitude=153.3665, latitude=-28.0145),
                    Coordinate(longitude=153.3680, latitude=-28.0145),
                    Coordinate(longitude=153.3680, latitude=-28.0160),
                    Coordinate(longitude=153.3665, latitude=-28.0160),
                ]],
                centroid=Coordinate(longitude=153.36725, latitude=-28.01525),
                source_crs="EPSG:4326",
            ),
            source="test",
        ),
    }
    return await renderer.render(
        RegionChunkMap(
            region_id="LOC123",
            region_name="Carrara",
            chunk_layout_version="chunk_layout_v1",
            total_parcel_count=2,
            chunk_count=1,
            chunks=[
                RegionChunk(
                    chunk_id="LOC123-chunk-001",
                    chunk_index=1,
                    region_id="LOC123",
                    region_name="Carrara",
                    parcel_ids=["parcel-1", "parcel-2"],
                    parcel_count=2,
                    bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
                    bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
                )
            ],
        ),
        ImageryFrame(
            fragment_id="LOC123-chunk-map",
            image_uri="https://example.com/background.jpg",
            provider="test",
            content_type="image/jpeg",
            image_bytes=output.getvalue(),
            width_px=400,
            height_px=300,
        ),
        parcels,
    )


def test_chunk_map_renderer_returns_png_overlay():
    rendered = __import__("asyncio").run(_render())

    assert rendered.startswith(b"\x89PNG")
    image = PILImage.open(BytesIO(rendered)).convert("RGB")
    assert image.getpixel((200, 150)) != (163, 163, 163)

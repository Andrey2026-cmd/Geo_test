from io import BytesIO

import pytest

PILImage = pytest.importorskip("PIL.Image")

from src.domain.geo import CadastralParcel, Coordinate, MapFragment, ParcelGeometry, RegionChunk
from src.domain.imagery import ImageryFrame
from src.services.geo_processing.selected_chunk_preview import (
    _parcel_display_label,
    _project_x,
    _project_y,
    render_selected_chunk_cadastre_preview,
    render_selected_chunk_preview,
)


def test_selected_chunk_preview_renders_only_chunk_overlay():
    image = PILImage.new("RGB", (800, 600), color="#A3A3A3")
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    frame = ImageryFrame(
        fragment_id="LOC123-chunk-001",
        image_uri="https://example.com/source.jpg",
        provider="test",
        content_type="image/jpeg",
        image_bytes=buffer.getvalue(),
        width_px=800,
        height_px=600,
    )
    chunk = RegionChunk(
        chunk_id="LOC123-chunk-001",
        chunk_index=1,
        region_id="LOC123",
        region_name="Carrara",
        parcel_ids=["parcel-1", "parcel-2"],
        parcel_count=2,
        bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
        bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
    )
    fragments = [
        MapFragment(
            fragment_id="fragment-1",
            region_id="LOC123-chunk-001",
            parcel_ids=["parcel-1"],
            analysis_parcel_ids=["parcel-1"],
            deferred_parcel_ids=[],
            bbox_min=Coordinate(longitude=153.361, latitude=-28.011),
            bbox_max=Coordinate(longitude=153.363, latitude=-28.0125),
            target_width_px=800,
            target_height_px=600,
        ),
        MapFragment(
            fragment_id="fragment-2",
            region_id="LOC123-chunk-001",
            parcel_ids=["parcel-2"],
            analysis_parcel_ids=["parcel-2"],
            deferred_parcel_ids=[],
            bbox_min=Coordinate(longitude=153.364, latitude=-28.013),
            bbox_max=Coordinate(longitude=153.366, latitude=-28.0145),
            target_width_px=800,
            target_height_px=600,
        ),
    ]

    rendered = render_selected_chunk_preview(
        frame=frame,
        chunk=chunk,
        fragments=fragments,
    )

    assert rendered.startswith(b"\x89PNG")
    source_image = PILImage.open(BytesIO(frame.image_bytes)).convert("RGB")
    rendered_image = PILImage.open(BytesIO(rendered)).convert("RGB")
    assert rendered_image.getpixel((30, 30)) != (163, 163, 163)
    assert rendered_image.getpixel((400, 300)) == source_image.getpixel((400, 300))


def test_selected_chunk_cadastre_preview_renders_parcel_overlay():
    image = PILImage.new("RGB", (800, 600), color="#A3A3A3")
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    frame = ImageryFrame(
        fragment_id="LOC123-chunk-001",
        image_uri="https://example.com/source.jpg",
        provider="test",
        content_type="image/jpeg",
        image_bytes=buffer.getvalue(),
        width_px=800,
        height_px=600,
    )
    chunk = RegionChunk(
        chunk_id="LOC123-chunk-001",
        chunk_index=1,
        region_id="LOC123",
        region_name="Carrara",
        parcel_ids=["parcel-1", "parcel-2"],
        parcel_count=2,
        bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
        bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
    )
    cadastre_parcels = [
        CadastralParcel(
            parcel_id="parcel-1",
            lot_plan="1RP100001",
            address_text="12 Riverwalk Drive, Carrara",
            region_id="LOC123",
            geometry=ParcelGeometry(
                geometry_type="polygon",
                rings=[[
                    Coordinate(longitude=153.361, latitude=-28.011),
                    Coordinate(longitude=153.362, latitude=-28.011),
                    Coordinate(longitude=153.362, latitude=-28.012),
                ]],
                centroid=Coordinate(longitude=153.3615, latitude=-28.0115),
                source_crs="EPSG:4326",
            ),
            source="test",
        )
    ]

    rendered = render_selected_chunk_cadastre_preview(
        frame=frame,
        chunk=chunk,
        parcels=cadastre_parcels,
    )

    assert rendered.startswith(b"\x89PNG")
    source_image = PILImage.open(BytesIO(frame.image_bytes)).convert("RGB")
    rendered_image = PILImage.open(BytesIO(rendered)).convert("RGB")
    centroid_x = _project_x(cadastre_parcels[0].geometry.centroid.longitude, chunk.bbox_min.longitude, 0.01, 800)
    centroid_y = _project_y(cadastre_parcels[0].geometry.centroid.latitude, chunk.bbox_min.latitude, 0.01, 600)
    assert rendered_image.getpixel((30, 30)) != (163, 163, 163)
    assert rendered_image.getpixel((centroid_x, centroid_y)) != source_image.getpixel((centroid_x, centroid_y))


def test_parcel_display_label_prefers_lot_plan():
    parcel = CadastralParcel(
        parcel_id="parcel-1",
        lot_plan="1RP100001",
        address_text="12 Riverwalk Drive, Carrara",
        region_id="LOC123",
        geometry=ParcelGeometry(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=153.361, latitude=-28.011),
                Coordinate(longitude=153.362, latitude=-28.011),
                Coordinate(longitude=153.362, latitude=-28.012),
            ]],
            centroid=Coordinate(longitude=153.3615, latitude=-28.0115),
            source_crs="EPSG:4326",
        ),
        source="test",
    )

    assert _parcel_display_label(parcel) == "1RP100001"

"""Render selected chunk images for user preview and cadastre-planning use."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

from src.domain.geo import CadastralParcel, MapFragment, RegionChunk
from src.domain.imagery import ImageryFrame

_PADDING = 24
_LABEL_MARGIN = 14
_LABEL_FONT_SIZE = 30
_PARCEL_LABEL_FONT_SIZE = 14
_FRAGMENT_LABEL_FONT_SIZE = 14


def render_selected_chunk_preview(
    *,
    frame: ImageryFrame,
    chunk: RegionChunk,
    fragments: list[MapFragment] | None = None,
) -> bytes:
    """Render a Drive-ready image for one selected chunk without fragment grid overlays."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ModuleNotFoundError as exc:
        raise RuntimeError("Pillow is required for selected chunk preview rendering but is not installed") from exc

    image = Image.open(BytesIO(frame.image_bytes)).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = _load_font(ImageFont, _FRAGMENT_LABEL_FONT_SIZE)
    title_font = _load_font(ImageFont, 20)

    region_min_lon = chunk.bbox_min.longitude
    region_max_lon = chunk.bbox_max.longitude
    region_min_lat = chunk.bbox_min.latitude
    region_max_lat = chunk.bbox_max.latitude
    lon_span = max(region_max_lon - region_min_lon, 1e-9)
    lat_span = max(region_max_lat - region_min_lat, 1e-9)

    _draw_chunk_title(draw, chunk=chunk, fragment_count=len(fragments or []), font=title_font)
    _draw_chunk_bounds(
        draw=draw,
        chunk=chunk,
        region_min_lon=region_min_lon,
        region_min_lat=region_min_lat,
        lon_span=lon_span,
        lat_span=lat_span,
        image_width=image.width,
        image_height=image.height,
    )

    composed = Image.alpha_composite(image, overlay).convert("RGB")
    output = BytesIO()
    composed.save(output, format="PNG")
    return output.getvalue()


def render_selected_chunk_cadastre_preview(
    *,
    frame: ImageryFrame,
    chunk: RegionChunk,
    parcels: list[CadastralParcel],
) -> bytes:
    """Render a selected chunk image with cadastral parcel boundaries and labels."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ModuleNotFoundError as exc:
        raise RuntimeError("Pillow is required for selected chunk cadastre preview rendering but is not installed") from exc

    image = Image.open(BytesIO(frame.image_bytes)).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = _load_font(ImageFont, _PARCEL_LABEL_FONT_SIZE)
    title_font = _load_font(ImageFont, 20)

    region_min_lon = chunk.bbox_min.longitude
    region_max_lon = chunk.bbox_max.longitude
    region_min_lat = chunk.bbox_min.latitude
    region_max_lat = chunk.bbox_max.latitude
    lon_span = max(region_max_lon - region_min_lon, 1e-9)
    lat_span = max(region_max_lat - region_min_lat, 1e-9)

    _draw_cadastre_title(draw, chunk=chunk, parcel_count=len(parcels), font=title_font)
    _draw_chunk_bounds(
        draw=draw,
        chunk=chunk,
        region_min_lon=region_min_lon,
        region_min_lat=region_min_lat,
        lon_span=lon_span,
        lat_span=lat_span,
        image_width=image.width,
        image_height=image.height,
    )
    _draw_parcel_boundaries(
        draw=draw,
        parcels=parcels,
        region_min_lon=region_min_lon,
        region_min_lat=region_min_lat,
        lon_span=lon_span,
        lat_span=lat_span,
        image_width=image.width,
        image_height=image.height,
        font=font,
    )

    composed = Image.alpha_composite(image, overlay).convert("RGB")
    output = BytesIO()
    composed.save(output, format="PNG")
    return output.getvalue()


def render_selected_chunk_planned_fragments_preview(
    *,
    frame: ImageryFrame,
    chunk: RegionChunk,
    fragments: list[MapFragment],
) -> bytes:
    """Render the selected chunk with Stage 1 planned fragment overlays."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ModuleNotFoundError as exc:
        raise RuntimeError("Pillow is required for planned fragments preview rendering but is not installed") from exc

    image = Image.open(BytesIO(frame.image_bytes)).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = _load_font(ImageFont, _LABEL_FONT_SIZE)
    title_font = _load_font(ImageFont, 20)

    region_min_lon = chunk.bbox_min.longitude
    region_max_lon = chunk.bbox_max.longitude
    region_min_lat = chunk.bbox_min.latitude
    region_max_lat = chunk.bbox_max.latitude
    lon_span = max(region_max_lon - region_min_lon, 1e-9)
    lat_span = max(region_max_lat - region_min_lat, 1e-9)

    _draw_chunk_title(draw, chunk=chunk, fragment_count=len(fragments), font=title_font)
    _draw_chunk_bounds(
        draw=draw,
        chunk=chunk,
        region_min_lon=region_min_lon,
        region_min_lat=region_min_lat,
        lon_span=lon_span,
        lat_span=lat_span,
        image_width=image.width,
        image_height=image.height,
    )
    for index, fragment in enumerate(fragments, start=1):
        _draw_fragment_geometry(
            draw=draw,
            fragment=fragment,
            fragment_index=index,
            region_min_lon=region_min_lon,
            region_min_lat=region_min_lat,
            lon_span=lon_span,
            lat_span=lat_span,
            image_width=image.width,
            image_height=image.height,
            font=font,
        )

    composed = Image.alpha_composite(image, overlay).convert("RGB")
    output = BytesIO()
    composed.save(output, format="PNG")
    return output.getvalue()


def _draw_chunk_title(draw, *, chunk: RegionChunk, fragment_count: int, font) -> None:
    """Draw the selected chunk identifier and fragment count as a compact title block."""
    draw.rounded_rectangle(
        [16, 16, 430, 86],
        radius=10,
        fill=(15, 23, 42, 210),
        outline=(255, 255, 255, 180),
        width=2,
    )
    draw.text(
        (30, 26),
        f"Selected chunk {chunk.chunk_index}",
        fill=(255, 255, 255, 255),
        font=font,
    )
    draw.text(
        (30, 52),
        chunk.chunk_id,
        fill=(191, 219, 254, 255),
        font=font,
    )
    draw.text(
        (280, 52),
        f"Fragments: {fragment_count}",
        fill=(255, 255, 255, 255),
        font=font,
    )

def _draw_chunk_bounds(
    *,
    draw,
    chunk: RegionChunk,
    region_min_lon: float,
    region_min_lat: float,
    lon_span: float,
    lat_span: float,
    image_width: int,
    image_height: int,
) -> None:
    """Draw the selected chunk boundary on top of the imagery background."""
    left = _project_x(chunk.bbox_min.longitude, region_min_lon, lon_span, image_width)
    right = _project_x(chunk.bbox_max.longitude, region_min_lon, lon_span, image_width)
    top = _project_y(chunk.bbox_max.latitude, region_min_lat, lat_span, image_height)
    bottom = _project_y(chunk.bbox_min.latitude, region_min_lat, lat_span, image_height)
    draw.rounded_rectangle(
        [left, top, right, bottom],
        radius=10,
        fill=(37, 99, 235, 18),
        outline=(37, 99, 235, 235),
        width=5,
    )


def _draw_fragment_geometry(
    *,
    draw,
    fragment: MapFragment,
    fragment_index: int,
    region_min_lon: float,
    region_min_lat: float,
    lon_span: float,
    lat_span: float,
    image_width: int,
    image_height: int,
    font,
) -> None:
    """Draw one planned Stage 1 fragment boundary and its label."""
    left = _project_x(fragment.bbox_min.longitude, region_min_lon, lon_span, image_width)
    right = _project_x(fragment.bbox_max.longitude, region_min_lon, lon_span, image_width)
    top = _project_y(fragment.bbox_max.latitude, region_min_lat, lat_span, image_height)
    bottom = _project_y(fragment.bbox_min.latitude, region_min_lat, lat_span, image_height)
    draw.rounded_rectangle(
        [left, top, right, bottom],
        radius=8,
        fill=(220, 38, 38, 18),
        outline=(220, 38, 38, 235),
        width=3,
    )
    label = str(fragment_index)
    label_box = draw.textbbox((0, 0), label, font=font)
    label_w = (label_box[2] - label_box[0]) + 12
    label_h = (label_box[3] - label_box[1]) + 10
    label_left = max(left + _LABEL_MARGIN, min(right - _LABEL_MARGIN - label_w, image_width - _LABEL_MARGIN - label_w))
    label_top = max(top + _LABEL_MARGIN, min(bottom - _LABEL_MARGIN - label_h, image_height - _LABEL_MARGIN - label_h))
    draw.rounded_rectangle(
        [label_left, label_top, label_left + label_w, label_top + label_h],
        radius=6,
        fill=(255, 255, 255, 235),
        outline=(220, 38, 38, 235),
        width=2,
    )
    draw.text((label_left + 6, label_top + 5), label, fill=(220, 38, 38, 255), font=font)


def _draw_cadastre_title(draw, *, chunk: RegionChunk, parcel_count: int, font) -> None:
    """Draw the selected chunk title for cadastral planning output."""
    draw.rounded_rectangle(
        [16, 16, 520, 86],
        radius=10,
        fill=(15, 23, 42, 210),
        outline=(255, 255, 255, 180),
        width=2,
    )
    draw.text(
        (30, 26),
        f"{chunk.region_name} chunk {chunk.chunk_index} cadastre",
        fill=(255, 255, 255, 255),
        font=font,
    )
    draw.text(
        (30, 52),
        chunk.chunk_id,
        fill=(191, 219, 254, 255),
        font=font,
    )
    draw.text(
        (360, 52),
        f"Parcels: {parcel_count}",
        fill=(255, 255, 255, 255),
        font=font,
    )


def _draw_parcel_boundaries(
    *,
    draw,
    parcels: list[CadastralParcel],
    region_min_lon: float,
    region_min_lat: float,
    lon_span: float,
    lat_span: float,
    image_width: int,
    image_height: int,
    font,
) -> None:
    """Draw cadastral parcel outlines and short labels over the selected chunk."""
    for parcel in parcels:
        for ring in parcel.geometry.rings:
            points = [
                (
                    _project_x(point.longitude, region_min_lon, lon_span, image_width),
                    _project_y(point.latitude, region_min_lat, lat_span, image_height),
                )
                for point in ring
            ]
            if len(points) >= 2:
                draw.line(points + [points[0]], fill=(255, 255, 255, 175), width=2)
        centroid_x = _project_x(parcel.geometry.centroid.longitude, region_min_lon, lon_span, image_width)
        centroid_y = _project_y(parcel.geometry.centroid.latitude, region_min_lat, lat_span, image_height)
        label = _parcel_display_label(parcel)
        label_box = draw.textbbox((0, 0), label, font=font)
        label_w = (label_box[2] - label_box[0]) + 14
        label_h = (label_box[3] - label_box[1]) + 10
        left = max(8, min(image_width - label_w - 8, centroid_x - (label_w // 2)))
        top = max(92, min(image_height - label_h - 8, centroid_y - (label_h // 2)))
        draw.rounded_rectangle(
            [left, top, left + label_w, top + label_h],
            radius=8,
            fill=(30, 41, 59, 220),
        )
        draw.text((left + 7, top + 4), label, fill=(255, 255, 255, 255), font=font)


def _parcel_display_label(parcel: CadastralParcel) -> str:
    """Return the stable cadastral label shown on chunk parcel previews."""
    lot_plan = str(parcel.lot_plan or "").strip()
    if lot_plan:
        return lot_plan
    parcel_id = str(parcel.parcel_id or "").strip()
    if parcel_id:
        return parcel_id[-12:]
    return "parcel"


def _project_x(longitude: float, min_longitude: float, span: float, width: int) -> int:
    usable = width - (_PADDING * 2)
    return int(_PADDING + ((longitude - min_longitude) / span) * usable)


def _project_y(latitude: float, min_latitude: float, span: float, height: int) -> int:
    usable = height - (_PADDING * 2)
    normalized = (latitude - min_latitude) / span
    return int((height - _PADDING) - (normalized * usable))


def _load_font(image_font_module, size: int):
    """Load a readable font with a deterministic fallback."""
    pil_dir = Path(image_font_module.__file__).resolve().parent
    candidates = [
        pil_dir / "fonts" / "DejaVuSans-Bold.ttf",
        pil_dir / "fonts" / "DejaVuSans.ttf",
    ]
    for candidate in candidates:
        if candidate.exists():
            return image_font_module.truetype(str(candidate), size=size)
    try:
        return image_font_module.truetype("DejaVuSans-Bold.ttf", size=size)
    except Exception:
        return image_font_module.load_default()

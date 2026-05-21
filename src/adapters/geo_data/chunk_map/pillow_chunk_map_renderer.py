"""Pillow-backed renderer for numbered chunk maps over imagery backgrounds."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

from src.domain.contracts.geo_ports import ChunkMapRendererPort
from src.domain.geo import CadastralParcel, RegionChunkMap
from src.domain.imagery import ImageryFrame

_PADDING = 24
_LABEL_FONT_SIZE = 42


class PillowChunkMapRenderer(ChunkMapRendererPort):
    """Render chunk boundaries and numbers over a real imagery background."""

    async def render(
        self,
        chunk_map: RegionChunkMap,
        frame: ImageryFrame,
        parcels_by_id: dict[str, CadastralParcel],
    ) -> bytes:
        try:
            from PIL import Image, ImageDraw, ImageFont
        except ModuleNotFoundError as exc:
            raise RuntimeError("Pillow is required for chunk map rendering but is not installed") from exc

        image = Image.open(BytesIO(frame.image_bytes)).convert("RGBA")
        overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        font = _load_font(ImageFont, _LABEL_FONT_SIZE)
        title_font = _load_font(ImageFont, 20)

        region_min_lon = min(chunk.bbox_min.longitude for chunk in chunk_map.chunks)
        region_max_lon = max(chunk.bbox_max.longitude for chunk in chunk_map.chunks)
        region_min_lat = min(chunk.bbox_min.latitude for chunk in chunk_map.chunks)
        region_max_lat = max(chunk.bbox_max.latitude for chunk in chunk_map.chunks)
        lon_span = max(region_max_lon - region_min_lon, 1e-9)
        lat_span = max(region_max_lat - region_min_lat, 1e-9)

        for chunk in chunk_map.chunks:
            fill_color = _chunk_fill(chunk.status)
            outline_color = _chunk_outline(chunk.status)
            left, top, right, bottom = _draw_chunk_bounds(
                draw=draw,
                chunk=chunk,
                region_min_lon=region_min_lon,
                region_min_lat=region_min_lat,
                lon_span=lon_span,
                lat_span=lat_span,
                image_width=image.width,
                image_height=image.height,
                fill_color=fill_color,
                outline_color=outline_color,
            )

            label = str(chunk.chunk_index)
            center_x = int((left + right) / 2)
            center_y = int((top + bottom) / 2)
            label_box = draw.textbbox((0, 0), label, font=font)
            label_w = label_box[2] - label_box[0]
            label_h = label_box[3] - label_box[1]
            draw.text(
                (
                    center_x - int(label_w / 2),
                    center_y - int(label_h / 2) - 2,
                ),
                label,
                fill=(255, 255, 255, 255),
                font=font,
                stroke_width=3,
                stroke_fill=(15, 23, 42, 255),
            )

        draw.rounded_rectangle(
            [16, 16, 320, 72],
            radius=10,
            fill=(15, 23, 42, 210),
            outline=(255, 255, 255, 180),
            width=2,
        )
        draw.text(
            (30, 28),
            f"{chunk_map.region_name} | chunks: {chunk_map.chunk_count}",
            fill=(255, 255, 255, 255),
            font=title_font,
        )

        composed = Image.alpha_composite(image, overlay).convert("RGB")
        output = BytesIO()
        composed.save(output, format="PNG")
        return output.getvalue()


def _draw_chunk_bounds(
    *,
    draw,
    chunk,
    region_min_lon: float,
    region_min_lat: float,
    lon_span: float,
    lat_span: float,
    image_width: int,
    image_height: int,
    fill_color: tuple[int, int, int, int],
    outline_color: tuple[int, int, int, int],
) -> tuple[int, int, int, int]:
    """Draw only the chunk bbox and return its bounds for label placement."""
    left = _project_x(chunk.bbox_min.longitude, region_min_lon, lon_span, image_width)
    right = _project_x(chunk.bbox_max.longitude, region_min_lon, lon_span, image_width)
    top = _project_y(chunk.bbox_max.latitude, region_min_lat, lat_span, image_height)
    bottom = _project_y(chunk.bbox_min.latitude, region_min_lat, lat_span, image_height)
    draw.rounded_rectangle(
        [left, top, right, bottom],
        radius=10,
        fill=fill_color,
        outline=outline_color,
                width=4,
            )
    return left, top, right, bottom


def _project_x(longitude: float, min_longitude: float, span: float, width: int) -> int:
    usable = width - (_PADDING * 2)
    return int(_PADDING + ((longitude - min_longitude) / span) * usable)


def _project_y(latitude: float, min_latitude: float, span: float, height: int) -> int:
    usable = height - (_PADDING * 2)
    normalized = (latitude - min_latitude) / span
    return int((height - _PADDING) - (normalized * usable))


def _chunk_fill(status: str) -> tuple[int, int, int, int]:
    return {
        "completed": (22, 163, 74, 55),
        "partial": (245, 158, 11, 60),
        "failed": (225, 29, 72, 60),
        "not_started": (37, 99, 235, 50),
    }.get(status, (37, 99, 235, 50))


def _chunk_outline(status: str) -> tuple[int, int, int, int]:
    return {
        "completed": (22, 163, 74, 230),
        "partial": (245, 158, 11, 230),
        "failed": (225, 29, 72, 230),
        "not_started": (37, 99, 235, 230),
    }.get(status, (37, 99, 235, 230))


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

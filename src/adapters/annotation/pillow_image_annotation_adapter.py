"""Pillow-backed image annotation adapter for Stage 2 review artifacts."""
from __future__ import annotations

from io import BytesIO

from src.domain.annotation import AnnotationObject
from src.domain.contracts.geo_ports import ImageAnnotationPort
from src.domain.imagery import ImageryFrame


class PillowImageAnnotationAdapter(ImageAnnotationPort):
    """Render backend-owned bbox annotations over source imagery."""

    async def annotate(self, frame: ImageryFrame, objects: list[AnnotationObject]) -> bytes:
        try:
            from PIL import Image, ImageDraw, ImageFont
        except ModuleNotFoundError as exc:
            raise RuntimeError("Pillow is required for image annotation but is not installed") from exc

        image = Image.open(BytesIO(frame.image_bytes)).convert("RGB")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default()

        for annotation in objects:
            color = _severity_color(annotation.severity)
            left = annotation.zone.x
            top = annotation.zone.y
            right = left + annotation.zone.width
            bottom = top + annotation.zone.height
            draw.rectangle([left, top, right, bottom], outline=color, width=4)
            text = f"{annotation.parcel_id}: {annotation.label}"
            text_left = max(0, left)
            text_top = max(0, top - 14)
            draw.rectangle(
                [text_left, text_top, text_left + (len(text) * 7) + 6, text_top + 14],
                fill=color,
            )
            draw.text((text_left + 3, text_top + 1), text, fill="white", font=font)

        output = BytesIO()
        image.save(output, format="JPEG", quality=92)
        return output.getvalue()


def _severity_color(severity: str) -> str:
    return {
        "high": "#E11D48",
        "medium": "#F59E0B",
        "low": "#2563EB",
    }.get(severity, "#2563EB")

"""Build backend-owned annotation objects from parcel findings."""
from __future__ import annotations

from src.domain.annotation import AnnotationObject
from src.domain.imagery import VisionFinding


def build_annotation_objects(*, findings: list[VisionFinding]) -> list[AnnotationObject]:
    """Convert parcel findings into drawable annotation instructions."""
    objects: list[AnnotationObject] = []
    for finding in findings:
        objects.append(
            AnnotationObject(
                parcel_id=finding.parcel_id,
                label=finding.feature.feature_label,
                zone=finding.image_zone,
                severity=_severity_from_confidence(finding.confidence),
            )
        )
    return objects


def _severity_from_confidence(confidence: float) -> str:
    if confidence >= 0.85:
        return "high"
    if confidence >= 0.7:
        return "medium"
    return "low"

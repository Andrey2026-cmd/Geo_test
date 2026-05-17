"""Canonical processing step keys for Geo-AI idempotency."""


class StepKeys:
    """Stable step names used by task state and idempotency guards."""

    TELEGRAM_ACK = "telegram_ack"
    GEO_INTAKE = "geo_intake"
    REGION_RESOLUTION = "region_resolution"
    PARCEL_FETCH = "parcel_fetch"
    FRAGMENT_BUILD = "fragment_build"
    IMAGERY_FETCH = "imagery_fetch"
    VISION_ANALYSIS = "vision_analysis"
    SCORING = "scoring"
    ANNOTATION = "annotation"
    DRIVE_UPLOAD = "drive_upload"
    SHEETS_EXPORT = "sheets_export"

    @staticmethod
    def fragment_step(step: str, fragment_id: str) -> str:
        return f"{step}:fragment:{fragment_id}"

    @staticmethod
    def parcel_step(step: str, parcel_id: str) -> str:
        return f"{step}:parcel:{parcel_id}"

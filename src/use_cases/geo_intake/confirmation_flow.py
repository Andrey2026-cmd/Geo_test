"""Backend-owned helpers for region confirmation flow."""
from __future__ import annotations

from src.domain.geo import OfficialRegion, RegionCandidate
from src.domain.jobs import ProcessingJob

_YES_ALIASES = {"yes", "y", "confirm", "ok", "1", "да", "подтверждаю"}
_NO_ALIASES = {"no", "n", "cancel", "stop", "нет", "отмена"}


def build_confirmation_prompt(
    *,
    raw_text: str,
    intake_candidates: list[RegionCandidate],
    official_regions: list[OfficialRegion],
    language: str = "ru",
) -> str:
    """Build the Telegram confirmation prompt for one or more official regions."""
    normalized_language = _normalize_language(language)
    if len(official_regions) == 1:
        region = official_regions[0]
        if normalized_language == "en":
            return (
                f"I found the official region '{region.official_name}, {region.state}'.\n"
                f"Original input: {raw_text}\n"
                "Reply YES to confirm or NO to cancel."
            )
        return (
            f"Я нашел официальный район '{region.official_name}, {region.state}'.\n"
            f"Исходный ввод: {raw_text}\n"
            "Ответьте YES для подтверждения или NO для отмены."
        )

    lines = (
        [
            f"I found multiple official region matches for '{raw_text}'.",
            "Reply with the option number to continue:",
        ]
        if normalized_language == "en"
        else [
            f"Я нашел несколько официальных совпадений для '{raw_text}'.",
            "Ответьте номером варианта, чтобы продолжить:",
        ]
    )
    for index, region in enumerate(official_regions, start=1):
        lines.append(f"{index}. {region.official_name}, {region.state}")

    if intake_candidates:
        prefix = "Geo intake candidates" if normalized_language == "en" else "Кандидаты geo intake"
        lines.append(f"{prefix}: {', '.join(candidate.display_name for candidate in intake_candidates)}")
    return "\n".join(lines)


def classify_confirmation_reply(job: ProcessingJob, raw_text: str) -> tuple[str, int | None]:
    """Classify a chat reply while the job is waiting for region confirmation."""
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    if not normalized:
        return "invalid", None
    if normalized in _NO_ALIASES:
        return "cancel", None
    if len(job.confirmation_options) == 1 and normalized in _YES_ALIASES:
        return "confirm", 0
    if normalized.isdigit():
        selected = int(normalized) - 1
        if 0 <= selected < len(job.confirmation_options):
            return "confirm", selected
    return "invalid", None


def _normalize_language(language: str | None) -> str:
    normalized = str(language or "ru").strip().lower()
    return normalized if normalized in {"ru", "en"} else "ru"

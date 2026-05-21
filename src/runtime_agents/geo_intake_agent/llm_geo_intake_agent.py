"""LLM-backed implementation of the Geo intake agent port."""
from __future__ import annotations

import re

from src.domain.contracts.geo_ports import GeoIntakeAgentPort
from src.domain.geo import GeoIntakeInterpretation, RegionCandidate
from src.llm.llm_base_contracts import LLMMeta
from src.llm.llm_service import LLMService

_STATE_NORMALIZATION = {
    "queensland": "QLD",
    "qld": "QLD",
    "new south wales": "NSW",
    "nsw": "NSW",
    "victoria": "VIC",
    "vic": "VIC",
    "south australia": "SA",
    "sa": "SA",
    "western australia": "WA",
    "wa": "WA",
    "tasmania": "TAS",
    "tas": "TAS",
    "northern territory": "NT",
    "nt": "NT",
    "australian capital territory": "ACT",
    "act": "ACT",
}


def _normalize_state(value: object) -> str:
    normalized = str(value or "").strip()
    if not normalized:
        return "QLD"
    canonical = _STATE_NORMALIZATION.get(normalized.lower())
    if canonical:
        return canonical
    if len(normalized) <= 8:
        return normalized.upper()
    return "QLD"


class LLMGeoIntakeAgent(GeoIntakeAgentPort):
    """Interpret Telegram text into normalized region candidates."""

    def __init__(self, *, llm_service: LLMService) -> None:
        self._llm_service = llm_service

    async def interpret(self, raw_text: str) -> GeoIntakeInterpretation:
        """Run the structured intake task and map the output to a backend intent."""
        result = await self._llm_service.run(
            "geo_intake_task",
            payload={"raw_text": raw_text},
            meta=LLMMeta(channel="telegram"),
        )
        if not result.ok:
            message = result.error.get("message") if isinstance(result.error, dict) else "geo_intake_failed"
            raise ValueError(str(message or "geo_intake_failed"))

        payload = result.data or {}
        candidates = payload.get("region_candidates")
        if not isinstance(candidates, list):
            raise ValueError("geo_intake_region_candidates_required")

        mapped_candidates = [
            RegionCandidate(
                display_name=str(item.get("display_name") or item.get("official_name") or "").strip(),
                official_name=str(item.get("official_name") or item.get("display_name") or "").strip(),
                state=_normalize_state(item.get("state")),
                confidence=float(item.get("confidence") or 0),
                source=str(item.get("source") or "geo_intake_agent").strip() or "geo_intake_agent",
            )
            for item in candidates
            if isinstance(item, dict) and str(item.get("display_name") or item.get("official_name") or "").strip()
        ]
        chunk_ids = [int(item) for item in payload.get("chunk_ids", []) if isinstance(item, int) and item > 0]
        fallback_chunk_ids = _extract_chunk_ids_from_text(raw_text)
        merged_chunk_ids = sorted({*chunk_ids, *fallback_chunk_ids})
        selection_mode = _normalize_selection_mode(payload.get("selection_mode")) or _extract_selection_mode_from_text(raw_text)
        selected_fragment_index = _coerce_positive_int(payload.get("selected_fragment_index"))
        if selected_fragment_index is None:
            selected_fragment_index = _extract_fragment_index_from_text(raw_text)
        selected_parcel_query = str(payload.get("selected_parcel_query") or "").strip() or None
        if selected_parcel_query is None:
            selected_parcel_query = _extract_parcel_query_from_text(raw_text)
        intent = str(payload.get("intent") or "show_chunk_map").strip() or "show_chunk_map"
        if merged_chunk_ids:
            intent = "run_chunks"
        return GeoIntakeInterpretation(
            intent=intent,
            raw_text=str(payload.get("raw_text") or raw_text).strip() or raw_text,
            region_candidates=mapped_candidates,
            chunk_ids=merged_chunk_ids,
            selection_mode=selection_mode,
            selected_fragment_index=selected_fragment_index,
            selected_parcel_query=selected_parcel_query,
            needs_clarification=bool(payload.get("needs_clarification")),
            confirmation_text=str(payload.get("confirmation_text") or raw_text).strip() or raw_text,
        )


def _extract_chunk_ids_from_text(raw_text: str) -> list[int]:
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    if not normalized:
        return []
    if not re.search(r"\bchunk(?:s)?\b|\u0447\u0430\u043d\u043a(?:\u0438|\u0430|\u043e\u0432)?\b", normalized, flags=re.IGNORECASE):
        return []
    tail = re.split(
        r"\b(?:whole\s*chunk|full\s*chunk|ai\s*fragment|fragment|parcel|address|cadastre)\b",
        normalized,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return [int(value) for value in re.findall(r"\d+", tail) if int(value) > 0]

def _normalize_selection_mode(value: object) -> str | None:
    normalized = str(value or "").strip().lower()
    if normalized in {"whole_chunk", "ai_fragment", "cadastral_parcel"}:
        return normalized
    return None


def _coerce_positive_int(value: object) -> int | None:
    try:
        parsed = int(str(value).strip())
    except (TypeError, ValueError, AttributeError):
        return None
    return parsed if parsed > 0 else None


def _extract_selection_mode_from_text(raw_text: str) -> str | None:
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    if not normalized:
        return None
    if re.search(r"\b(whole\s*chunk|full\s*chunk|весь\s*чанк|полный\s*чанк)\b", normalized):
        return "whole_chunk"
    if re.search(r"\b(ai\s*fragment|fragment|фрагмент(?:ы|а)?|puzzle)\b", normalized):
        return "ai_fragment"
    if re.search(r"\b(parcel|address|участок|адрес|cadastre|кадастр)\b", normalized):
        return "cadastral_parcel"
    return None


def _extract_fragment_index_from_text(raw_text: str) -> int | None:
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    if not re.search(r"\b(?:fragment|ai\s*fragment|puzzle)\b", normalized):
        return None
    tail = re.split(r"\b(?:ai\s*fragment|fragment|puzzle)\b", normalized, maxsplit=1)[-1]
    matches = [int(value) for value in re.findall(r"\b\d+\b", tail) if int(value) > 0]
    return matches[0] if matches else None

def _extract_parcel_query_from_text(raw_text: str) -> str | None:
    normalized = " ".join(str(raw_text or "").strip().split())
    lowered = normalized.lower()
    for keyword in ("parcel", "address", "участок", "адрес", "cadastre", "кадастр"):
        index = lowered.find(keyword)
        if index >= 0:
            tail = normalized[index + len(keyword) :].strip(" ,:-")
            return tail or None
    return None

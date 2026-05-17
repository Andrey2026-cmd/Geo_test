"""Deprecated internal assistant task routes.

GeoProperty Scout does not expose assistant memory summary tasks. The module is
kept as an empty router so legacy imports fail closed without reactivating
memory runtime behavior.
"""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()

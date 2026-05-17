"""Firestore-backed persistence adapters for GeoProperty operational state."""

from .task_state_repository import FirestoreTaskStateRepository

__all__ = ["FirestoreTaskStateRepository"]

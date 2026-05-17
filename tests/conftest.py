import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.settings import load_settings

# Minimal defaults for modules that initialize services during import.
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test-token")
os.environ.setdefault("GCP_PROJECT_ID", "test-project")
os.environ.setdefault("PUBSUB_TOPIC_NAME", "test-topic")
os.environ.setdefault("VERTEX_PROJECT", "test-project")
os.environ.setdefault("VERTEX_LOCATION", "us-central1")
os.environ.setdefault("VERTEX_TEXT_MODEL", "gemini-2.5-flash")
os.environ.setdefault("VERTEX_VISION_MODEL", "gemini-2.5-flash")
os.environ.setdefault("ENVIRONMENT", "test")


@pytest.fixture(autouse=True)
def _isolate_settings_cache():
    """Ensure cached settings do not leak across tests/process env mutations."""
    load_settings.cache_clear()
    yield
    load_settings.cache_clear()

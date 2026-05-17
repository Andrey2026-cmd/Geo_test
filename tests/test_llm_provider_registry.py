from dataclasses import dataclass

from src.llm.providers.fake_provider import FakeProvider
from src.llm.providers.gemini_structured_provider import GeminiStructuredProvider
from src.llm.providers.registry import get_provider


@dataclass
class _Settings:
    llm_provider: str
    vertex_project: str | None = None
    vertex_location: str | None = None
    vertex_text_model: str = "test-model"
    llm_model: str = "test-model"


def test_registry_returns_fake_provider():
    provider = get_provider(_Settings(llm_provider="fake"))
    assert isinstance(provider, FakeProvider)


def test_registry_returns_gemini_structured_provider():
    provider = get_provider(_Settings(llm_provider="gemini_structured", vertex_project="p", vertex_location="us-central1"))
    assert isinstance(provider, GeminiStructuredProvider)

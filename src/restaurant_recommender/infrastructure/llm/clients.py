"""LLM client construction helpers."""

from restaurant_recommender.application.llm import DisabledLLMClient, LLMClient
from restaurant_recommender.infrastructure.llm.groq import GroqLLMClient
from restaurant_recommender.settings import LLMMode, Settings


def build_llm_client(settings: Settings) -> LLMClient:
    """Create the configured LLM client, defaulting to disabled mode."""
    if settings.llm_mode is not LLMMode.GROQ:
        return DisabledLLMClient()
    assert settings.llm_model is not None
    assert settings.llm_api_key is not None
    return GroqLLMClient(
        model=settings.llm_model,
        api_key=settings.llm_api_key.get_secret_value(),
        timeout_seconds=settings.llm_timeout_seconds,
    )

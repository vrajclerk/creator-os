"""Factory for selecting the configured LLMProvider."""

from app.ai.providers.base import LLMProvider
from app.ai.providers.gemini import GeminiProvider
from app.ai.providers.openai_compat import MockLLMProvider, OpenAICompatibleProvider
from app.core.config import Settings


def get_llm_provider(settings: Settings) -> LLMProvider:
    """Return configured LLM provider implementation."""
    if settings.llm_primary_provider == "mock" or settings.app_env == "test":
        return MockLLMProvider()
    if settings.llm_primary_provider == "gemini":
        return GeminiProvider(
            api_key=settings.gemini_api_key,
            default_model=settings.gemini_editorial_model,
        )
    if settings.llm_primary_provider == "openai_compatible":
        return OpenAICompatibleProvider(
            provider_name="openai_compatible",
            base_url=settings.openrouter_base_url,
            api_key=settings.openrouter_api_key,
        )
    return OpenAICompatibleProvider(
        provider_name="ollama",
        base_url=f"{settings.ollama_base_url.rstrip('/')}/v1",
        default_model="llama3.1",
    )

"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings for API and worker processes."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["local", "staging", "production", "test"] = "local"
    app_name: str = "CreatorOS API"
    api_v1_prefix: str = "/api/v1"
    app_secret_key: str = "local-dev-insecure-secret-change-me"
    credential_encryption_key: str = ""
    allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/creatoros"
    database_url_sync: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/creatoros"

    # Auth (Supabase JWT verification)
    auth_mode: Literal["supabase_jwt"] = "supabase_jwt"
    supabase_url: str = ""
    supabase_jwt_secret: str = ""
    supabase_jwt_audience: str = "authenticated"

    # AI providers
    llm_primary_provider: Literal["gemini", "openai_compatible", "ollama", "mock"] = "gemini"
    gemini_api_key: str = ""
    gemini_fast_model: str = "gemini-2.5-flash-lite"
    gemini_editorial_model: str = "gemini-2.5-flash"
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    ollama_base_url: str = "http://localhost:11434"
    max_daily_generation_jobs: int = 100

    # Research
    research_search_provider: Literal["duckduckgo", "tavily", "none"] = "duckduckgo"
    tavily_api_key: str = ""
    research_cache_ttl_hours: int = 168
    research_max_response_bytes: int = 2_097_152

    # Worker
    worker_poll_interval_seconds: float = 2.0
    worker_lease_timeout_seconds: int = 600

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()

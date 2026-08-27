"""
Central application configuration.

All secrets and environment-specific values are loaded from a `.env` file
using pydantic-settings. Nothing here is hardcoded — this file only defines
which variables exist and their types/defaults.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # --- OpenRouter (LLM) ---
    OPENROUTER_API_KEY: str
    OPENROUTER_MODEL: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"

    # --- Aviationstack (Flights) ---
    AVIATIONSTACK_API_KEY: str
    AVIATIONSTACK_BASE_URL: str = "https://api.aviationstack.com/v1"

    # --- Geoapify (Places) ---
    GEOAPIFY_API_KEY: str
    GEOAPIFY_BASE_URL: str = "https://api.geoapify.com"

    # --- App settings ---
    APP_NAME: str = "TripWise"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance — loaded once per process."""
    return Settings()
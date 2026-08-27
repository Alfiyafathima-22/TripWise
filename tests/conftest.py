"""
Shared pytest fixtures for the TripWise test suite.

No test in this suite makes a real network call to OpenRouter, Amadeus,
or Geoapify — every external dependency is mocked at the service/LLM
boundary. The dummy credentials below exist only so `Settings()` (which
has no defaults for API keys, by design) can be constructed during
import/collection.
"""

import os

# Set BEFORE any `app.*` module is imported, since app.core.config.get_settings
# is read at import time in several modules (e.g. app/main.py).
os.environ.setdefault("OPENROUTER_API_KEY", "test-openrouter-key")
os.environ.setdefault("AMADEUS_CLIENT_ID", "test-amadeus-client-id")
os.environ.setdefault("AMADEUS_CLIENT_SECRET", "test-amadeus-client-secret")
os.environ.setdefault("GEOAPIFY_API_KEY", "test-geoapify-key")

import pytest  # noqa: E402

from app.core.config import get_settings  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_settings_cache():
    """Ensures each test sees a fresh Settings() built from current env vars,
    since get_settings() is process-cached with @lru_cache."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()

"""
Tests for app/core/config.py.
"""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_missing_api_keys_raise_validation_error(monkeypatch):
    """Missing required API keys should raise a validation error."""

    for var in (
        "OPENROUTER_API_KEY",
        "GEOAPIFY_API_KEY",
        "AVIATIONSTACK_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_load_with_all_required_vars_present(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k1")
    monkeypatch.setenv("GEOAPIFY_API_KEY", "k4")
    monkeypatch.setenv("AVIATIONSTACK_API_KEY", "k5")

    settings = Settings(_env_file=None)

    assert settings.OPENROUTER_API_KEY == "k1"
    assert settings.GEOAPIFY_API_KEY == "k4"
    assert settings.AVIATIONSTACK_API_KEY == "k5"

    assert settings.APP_NAME == "TripWise"
"""
Focused tests for LLMClient initialization, covering the root cause of the
production ``LLM API key is required (GROQ_API_KEY)`` error.

The ``api_key`` parameter no longer binds ``settings.GROQ_API_KEY`` at import
time (function-definition time). It is resolved at call time inside
``__init__`` body, so ``LLMClient()`` picks up ``GROQ_API_KEY`` even when it is
not configured until after the module is imported.
"""

import pytest

from src.config import settings
from src.services.llm_client import LLMClient


class TestLLMClientInit:
    """Tests for LLMClient constructor behavior regarding GROQ_API_KEY."""

    def test_raises_when_groq_api_key_missing(self, monkeypatch):
        """LLMClient() must raise ValueError when GROQ_API_KEY is absent."""
        monkeypatch.setattr(settings, "GROQ_API_KEY", None)

        with pytest.raises(ValueError, match="LLM API key is required"):
            LLMClient()

    def test_accepts_explicit_api_key(self, monkeypatch):
        """An explicitly passed api_key is used regardless of settings."""
        monkeypatch.setattr(settings, "GROQ_API_KEY", None)

        client = LLMClient(api_key="test-key-123")

        assert client.api_key == "test-key-123"

    def test_reads_groq_api_key_from_settings_at_call_time(self, monkeypatch):
        """
        ``LLMClient()`` reads GROQ_API_KEY at call time, not import time.

        Reproduces the production scenario: GROQ_API_KEY was not set at
        import time (so the default was None) but is available by the time
        ``LLMClient()`` is instantiated.
        """
        monkeypatch.setattr(settings, "GROQ_API_KEY", "env-key-456")

        client = LLMClient()

        assert client.api_key == "env-key-456"

    def test_explicit_key_overrides_settings(self, monkeypatch):
        """An explicitly passed api_key overrides the value in settings."""
        monkeypatch.setattr(settings, "GROQ_API_KEY", "env-key-456")

        client = LLMClient(api_key="explicit-key-789")

        assert client.api_key == "explicit-key-789"

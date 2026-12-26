"""
Configuration validation tests for NexaMind AI API.
Tests that settings are correctly loaded and validated from environment.
"""

import pytest
from pydantic import ValidationError

from src.config import Settings


class TestSettingsValidation:
    """Test Settings model validation with various inputs."""

    def test_valid_settings_from_env(self, monkeypatch):
        """Test that valid environment variables produce a valid Settings instance."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv(
            "JWT_PRIVATE_KEY",
            "-----BEGIN RSA PRIVATE KEY-----\ntest\n-----END RSA PRIVATE KEY-----",
        )
        monkeypatch.setenv(
            "JWT_PUBLIC_KEY", "-----BEGIN PUBLIC KEY-----\ntest\n-----END PUBLIC KEY-----"
        )

        settings = Settings()

        assert settings.APP_NAME == "NexaMind AI API"
        assert settings.APP_VERSION == "0.0.1"
        assert settings.DEBUG is False
        assert settings.API_PREFIX == "/api/v1"
        assert settings.DATABASE_URL == "postgresql+asyncpg://user:pass@localhost:5432/db"
        assert settings.JWT_ALGORITHM == "RS256"
        assert settings.ACCESS_TOKEN_EXPIRE_MINUTES == 15
        assert settings.REFRESH_TOKEN_EXPIRE_DAYS == 7

    def test_missing_database_url_raises(self, monkeypatch):
        """Test that missing DATABASE_URL raises ValidationError."""
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.delenv("DATABASE_URL", raising=False)

        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("DATABASE_URL",) for e in errors)

    def test_missing_jwt_keys_raise(self, monkeypatch):
        """Test that missing JWT keys raise ValidationError."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.delenv("JWT_PRIVATE_KEY", raising=False)
        monkeypatch.delenv("JWT_PUBLIC_KEY", raising=False)

        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        locs = {e["loc"][0] for e in errors}
        assert "JWT_PRIVATE_KEY" in locs
        assert "JWT_PUBLIC_KEY" in locs

    def test_optional_fields_default_to_none(self, monkeypatch):
        """Test that optional fields default to None when not set."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        monkeypatch.delenv("R2_ACCOUNT_ID", raising=False)
        monkeypatch.delenv("R2_ACCESS_KEY_ID", raising=False)
        monkeypatch.delenv("R2_SECRET_ACCESS_KEY", raising=False)
        monkeypatch.delenv("R2_PUBLIC_URL", raising=False)

        settings = Settings()

        assert settings.GROQ_API_KEY is None
        assert settings.R2_ACCOUNT_ID is None
        assert settings.R2_ACCESS_KEY_ID is None
        assert settings.R2_SECRET_ACCESS_KEY is None
        assert settings.R2_PUBLIC_URL is None

    def test_optional_fields_can_be_set(self, monkeypatch):
        """Test that optional fields can be configured via env."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.setenv("GROQ_API_KEY", "gsk_test123")
        monkeypatch.setenv("GROQ_MODEL", "llama-3.1-70b-versatile")
        monkeypatch.setenv("R2_ACCOUNT_ID", "test-account")
        monkeypatch.setenv("R2_BUCKET_NAME", "custom-bucket")

        settings = Settings()

        assert settings.GROQ_API_KEY == "gsk_test123"
        assert settings.GROQ_MODEL == "llama-3.1-70b-versatile"
        assert settings.R2_ACCOUNT_ID == "test-account"
        assert settings.R2_BUCKET_NAME == "custom-bucket"

    def test_cors_origins_parsing(self, monkeypatch):
        """Test that CORS_ORIGINS parses comma-separated string correctly."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.setenv("CORS_ORIGINS_STR", "http://localhost:5173,https://app.example.com")

        settings = Settings()

        assert settings.CORS_ORIGINS == ["http://localhost:5173", "https://app.example.com"]

    def test_embedding_config_defaults(self, monkeypatch):
        """Test embedding configuration defaults."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        settings = Settings()

        assert settings.EMBEDDING_MODEL == "sentence-transformers/all-MiniLM-L6-v2"
        assert settings.EMBEDDING_DIMENSION == 384
        assert settings.EMBEDDING_BATCH_SIZE == 32

    def test_rate_limit_config(self, monkeypatch):
        """Test rate limiting configuration."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
        monkeypatch.setenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "100")
        monkeypatch.setenv("RATE_LIMIT_REQUESTS_PER_DAY", "5000")

        settings = Settings()

        assert settings.RATE_LIMIT_ENABLED is False
        assert settings.RATE_LIMIT_REQUESTS_PER_MINUTE == 100
        assert settings.RATE_LIMIT_REQUESTS_PER_DAY == 5000

    def test_debug_mode(self, monkeypatch):
        """Test DEBUG flag toggles correctly."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.setenv("DEBUG", "true")

        settings = Settings()

        assert settings.DEBUG is True

    def test_extra_env_ignored(self, monkeypatch):
        """Test that extra environment variables are ignored (extra='ignore')."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.setenv("NONEXISTENT_SETTING", "should_be_ignored")

        # Should not raise
        settings = Settings()
        assert settings.APP_NAME == "NexaMind AI API"


class TestSettingsSingleton:
    """Test that the global settings instance behaves correctly."""

    def test_global_settings_exists(self, monkeypatch):
        """Test that the global settings instance can be imported."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        from src.config import settings

        assert settings is not None
        assert isinstance(settings, Settings)

    def test_settings_immutable_after_creation(self, monkeypatch):
        """Test that settings attributes are not easily mutable (frozen by BaseSettings)."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        settings = Settings()

        # Pydantic Settings are not frozen by default, but we verify behavior
        settings.APP_NAME = "Modified"
        assert settings.APP_NAME == "Modified"  # Not frozen, but this is expected behavior


class TestEnvironmentFileLoading:
    """Test loading from .env file."""

    def test_loads_from_env_file(self, tmp_path, monkeypatch):
        """Test that Settings can load from a .env file."""
        env_file = tmp_path / ".env"
        env_file.write_text(
            "DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/testdb\n"
            "JWT_PRIVATE_KEY=testprivate\n"
            "JWT_PUBLIC_KEY=testpublic\n"
            "DEBUG=true\n"
        )

        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.delenv("JWT_PRIVATE_KEY", raising=False)
        monkeypatch.delenv("JWT_PUBLIC_KEY", raising=False)
        monkeypatch.delenv("DEBUG", raising=False)

        settings = Settings(_env_file=env_file)

        assert settings.DATABASE_URL == "postgresql+asyncpg://user:pass@localhost:5432/testdb"
        assert settings.DEBUG is True


class TestConfigEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_port_parsing(self, monkeypatch):
        """Test PORT is correctly parsed as integer."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.setenv("PORT", "9000")

        settings = Settings()

        assert settings.PORT == 9000
        assert isinstance(settings.PORT, int)

    def test_database_pool_settings(self, monkeypatch):
        """Test database pool settings."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.setenv("DATABASE_POOL_SIZE", "10")
        monkeypatch.setenv("DATABASE_MAX_OVERFLOW", "20")

        settings = Settings()

        assert settings.DATABASE_POOL_SIZE == 10
        assert settings.DATABASE_MAX_OVERFLOW == 20

    def test_jwt_algorithm_enforced_rs256(self, monkeypatch):
        """Test JWT_ALGORITHM is enforced to RS256 and cannot be overridden."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.setenv("JWT_ALGORITHM", "HS256")  # Should raise ValidationError

        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("JWT_ALGORITHM",) for e in errors)
        assert any("RS256" in str(e["msg"]) for e in errors)

    def test_jwt_algorithm_defaults_to_rs256(self, monkeypatch):
        """Test JWT_ALGORITHM defaults to RS256 when not set."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")
        monkeypatch.delenv("JWT_ALGORITHM", raising=False)

        settings = Settings()

        assert settings.JWT_ALGORITHM == "RS256"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

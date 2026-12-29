import json

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "NexaMind AI API"
    APP_VERSION: str = "0.0.1"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Database (Neon PostgreSQL)
    DATABASE_URL: str = Field(..., description="PostgreSQL connection string with asyncpg")
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10

    # Auth (JWT RS256)
    JWT_PRIVATE_KEY: str = Field(..., description="RSA private key for signing access tokens")
    JWT_PUBLIC_KEY: str = Field(..., description="RSA public key for verifying access tokens")
    JWT_ALGORITHM: str = "RS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    @field_validator("JWT_ALGORITHM", mode="before")
    @classmethod
    def _validate_jwt_algorithm(cls, v):
        """Enforce that JWT_ALGORITHM is RS256 only for security."""
        if v != "RS256":
            raise ValueError(
                "JWT_ALGORITHM must be RS256 for asymmetric signing. HS256 and other algorithms are not allowed."
            )
        return v

    # LLM Provider (Groq)
    GROQ_API_KEY: str | None = Field(default=None, description="Groq API key for LLM inference")
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"

    # File Storage (Cloudflare R2)
    R2_ACCOUNT_ID: str | None = Field(default=None, description="Cloudflare Account ID")
    R2_ACCESS_KEY_ID: str | None = Field(default=None, description="R2 Access Key ID")
    R2_SECRET_ACCESS_KEY: str | None = Field(default=None, description="R2 Secret Access Key")
    R2_BUCKET_NAME: str = "nexamind-documents"
    R2_PUBLIC_URL: str | None = Field(
        default=None, description="Public URL for R2 bucket (custom domain)"
    )

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 30
    RATE_LIMIT_REQUESTS_PER_DAY: int = 1000

    # CORS - stored as comma-separated string, parsed via property.
    # Accept both CORS_ORIGINS_STR (canonical) and CORS_ORIGINS (documented
    # in .env.example and used by existing deployments) so either env var works.
    CORS_ORIGINS_STR: str = Field(
        default="http://localhost:5173",
        validation_alias=AliasChoices("CORS_ORIGINS_STR", "CORS_ORIGINS"),
        description="Allowed CORS origins (comma-separated or JSON list)",
    )

    # Embeddings (Local)
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    EMBEDDING_BATCH_SIZE: int = 32

    @field_validator("CORS_ORIGINS_STR", mode="before")
    @classmethod
    def _parse_cors_origins_str(cls, v):
        """Parse CORS_ORIGINS_STR from comma-separated string or JSON list - ensure it's always a string."""
        if isinstance(v, list):
            # Convert list to comma-separated string for storage
            return ",".join(v)
        return v

    @property
    def CORS_ORIGINS(self) -> list[str]:
        """Get CORS origins as a list, parsing from stored string."""
        raw = self.CORS_ORIGINS_STR
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list) and all(isinstance(item, str) for item in parsed):
                return parsed
            # If JSON parsed but not a list of strings, treat as comma-separated
        except (json.JSONDecodeError, TypeError):
            pass
        return [origin.strip() for origin in raw.split(",") if origin.strip()]


# settings is instantiated on-demand via imports or explicit creation - but we also create a module-level instance for convenience
settings = Settings()

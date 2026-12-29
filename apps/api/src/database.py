"""
Database configuration and session management for NexaMind AI API.
Implements SQLAlchemy 2.x asynchronous engine, session factory, and FastAPI dependency.
"""

from collections.abc import AsyncGenerator
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import settings

# asyncpg does not accept libpq-style ``sslmode``/``channel_binding`` query
# parameters in the DSN. Neon connection strings include them, so we strip
# them here and translate ``sslmode`` into an asyncpg-supported ``ssl`` arg.
_SSLMODE_TO_ASYNCPG: dict[str, object] = {
    "disable": False,
    "allow": "allow",
    "prefer": "prefer",
    "require": "require",
    "verify-ca": "verify-ca",
    "verify-full": "verify-full",
}


def _build_engine_args(url: str) -> tuple[str, dict]:
    parsed = urlparse(url)
    params = parse_qs(parsed.query, keep_blank_values=True)

    sslmode = params.pop("sslmode", [None])[0]
    params.pop("channel_binding", None)

    connect_args: dict = {}
    if sslmode is not None:
        if sslmode not in _SSLMODE_TO_ASYNCPG:
            raise ValueError(f"Unsupported sslmode: {sslmode!r}")
        connect_args["ssl"] = _SSLMODE_TO_ASYNCPG[sslmode]

    # Rebuild URL without libpq-only params
    new_query = urlencode({k: v[0] for k, v in params.items()})
    cleaned = urlunparse(parsed._replace(query=new_query))

    return cleaned, connect_args


# Create async engine for PostgreSQL with asyncpg
# pool_size and max_overflow come from validated application settings
_clean_url, _connect_args = _build_engine_args(settings.DATABASE_URL)

engine = create_async_engine(
    _clean_url,
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    pool_pre_ping=True,
    echo=settings.DEBUG,
    connect_args=_connect_args,
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy declarative models."""

    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields an asynchronous database session.
    Session lifecycle is managed by the async context manager.
    Rollback is performed on exception; commit is left to the caller.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise

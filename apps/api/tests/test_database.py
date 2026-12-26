"""
Tests for database module.
Tests engine creation, session factory, and get_db dependency using mocks.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class AsyncContextManagerFixture:
    """A proper async context manager that returns a configured session."""

    def __init__(self, session: AsyncMock, should_rollback_on_error: bool = False):
        self._session = session
        self._should_rollback_on_error = should_rollback_on_error
        self._closed = False

    async def __aenter__(self) -> AsyncMock:
        return self._session

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> bool:
        self._closed = True
        await self._session.close()
        if exc_type is not None:
            return False
        return False


class MockSessionFactory:
    """A callable that returns an async context manager."""

    def __init__(self, session: AsyncMock, should_rollback_on_error: bool = False):
        self._session = session
        self._should_rollback_on_error = should_rollback_on_error

    def __call__(self) -> AsyncContextManagerFixture:
        return AsyncContextManagerFixture(self._session, self._should_rollback_on_error)


class TestDatabaseEngine:
    """Test database engine creation and configuration."""

    def test_engine_created_with_correct_settings(self, monkeypatch):
        """Test that create_async_engine is called with correct parameters."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        with patch("sqlalchemy.ext.asyncio.create_async_engine") as mock_create_engine:
            mock_engine = MagicMock()
            mock_create_engine.return_value = mock_engine

            import src.database as database_module

            mock_create_engine.assert_called_once()
            call_kwargs = mock_create_engine.call_args.kwargs

            assert call_kwargs["pool_size"] == 5
            assert call_kwargs["max_overflow"] == 10
            assert call_kwargs["pool_pre_ping"] is True
            assert call_kwargs["echo"] is False

            assert database_module.engine is mock_engine

    def test_async_session_local_created(self, monkeypatch):
        """Test that async_sessionmaker is created with correct parameters."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        with (
            patch("sqlalchemy.ext.asyncio.create_async_engine") as mock_create_engine,
            patch("sqlalchemy.ext.asyncio.async_sessionmaker") as mock_sessionmaker,
        ):
            mock_engine = MagicMock()
            mock_create_engine.return_value = mock_engine
            mock_session_factory = MagicMock()
            mock_sessionmaker.return_value = mock_session_factory

            import src.database as database_module

            mock_sessionmaker.assert_called_once()
            call_kwargs = mock_sessionmaker.call_args.kwargs

            assert call_kwargs["bind"] is mock_engine
            assert call_kwargs["class_"].__name__ == "AsyncSession"
            assert call_kwargs["expire_on_commit"] is False
            assert call_kwargs["autocommit"] is False
            assert call_kwargs["autoflush"] is False

            assert database_module.AsyncSessionLocal is mock_session_factory


class TestBaseModel:
    """Test Base declarative class."""

    def test_base_is_declarative_base(self, monkeypatch):
        """Test that Base is a DeclarativeBase subclass."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        with patch("sqlalchemy.ext.asyncio.create_async_engine"):
            from sqlalchemy.orm import DeclarativeBase

            import src.database as database_module

            assert issubclass(database_module.Base, DeclarativeBase)


class TestGetDB:
    """Test get_db dependency function."""

    @pytest.mark.asyncio
    async def test_get_db_yields_session(self, monkeypatch):
        """Test that get_db yields a session without auto-commit."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.rollback = AsyncMock()
        mock_session.close = AsyncMock()

        mock_factory = MockSessionFactory(mock_session)

        with (
            patch("sqlalchemy.ext.asyncio.create_async_engine"),
            patch("sqlalchemy.ext.asyncio.async_sessionmaker", return_value=mock_factory),
        ):
            import src.database as database_module

            gen = database_module.get_db()
            try:
                session = await gen.__anext__()
                assert session is mock_session
            finally:
                await gen.aclose()

            mock_session.commit.assert_not_called()
            mock_session.rollback.assert_not_called()
            mock_session.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_db_rollbacks_on_error(self, monkeypatch):
        """Test that get_db rolls back on exception within the yielded scope."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.rollback = AsyncMock()
        mock_session.close = AsyncMock()

        mock_factory = MockSessionFactory(mock_session)

        with (
            patch("sqlalchemy.ext.asyncio.create_async_engine"),
            patch("sqlalchemy.ext.asyncio.async_sessionmaker", return_value=mock_factory),
        ):
            import src.database as database_module

            gen = database_module.get_db()

            # Get the first yielded session
            await gen.__anext__()

            # Throw an exception into the generator at the yield point
            # In Python 3.12, athrow() with single arg throws the exception directly into the generator
            # The generator catches it in its except block, rolls back, and re-raises
            # The re-raised exception propagates through the async context manager's __aexit__
            with pytest.raises(ValueError, match="test error"):
                await gen.athrow(ValueError("test error"))

            # Close the generator (which triggers __aexit__)
            await gen.aclose()

            mock_session.rollback.assert_called_once()
            mock_session.close.assert_called_once()
            mock_session.commit.assert_not_called()


class TestEngineShutdown:
    """Test engine disposal / shutdown."""

    @pytest.mark.asyncio
    async def test_engine_can_be_disposed(self, monkeypatch):
        """Test that engine dispose method is callable."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        with patch("sqlalchemy.ext.asyncio.create_async_engine") as mock_create_engine:
            mock_engine = AsyncMock()
            mock_engine.dispose = AsyncMock()
            mock_create_engine.return_value = mock_engine

            import src.database as database_module

            await database_module.engine.dispose()

            mock_engine.dispose.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

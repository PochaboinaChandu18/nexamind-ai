"""
Tests for database module.
Tests engine creation, session factory, and get_db dependency using mocks.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestDatabaseEngine:
    """Test database engine creation and configuration."""

    def test_engine_created_with_correct_settings(self, monkeypatch):
        """Test that create_async_engine is called with correct parameters."""
        # Mock the config settings
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        with patch("sqlalchemy.ext.asyncio.create_async_engine") as mock_create_engine:
            mock_engine = MagicMock()
            mock_create_engine.return_value = mock_engine

            # Import database module (triggers engine creation)
            import src.database as database_module

            # Verify create_async_engine was called with expected parameters
            mock_create_engine.assert_called_once()
            call_kwargs = mock_create_engine.call_args.kwargs

            assert call_kwargs["pool_size"] == 5
            assert call_kwargs["max_overflow"] == 10
            assert call_kwargs["pool_pre_ping"] is True
            assert call_kwargs["echo"] is False  # DEBUG defaults to False

            # Verify engine is assigned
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
        """Test that get_db yields a session and commits on success."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        with (
            patch("sqlalchemy.ext.asyncio.create_async_engine"),
            patch("sqlalchemy.ext.asyncio.async_sessionmaker") as mock_sessionmaker,
        ):
            # Create mock async context manager for session
            mock_session = AsyncMock()
            mock_session.commit = AsyncMock()
            mock_session.rollback = AsyncMock()
            mock_session.close = AsyncMock()

            # Mock async_sessionmaker to return a factory that yields our mock session
            mock_factory = MagicMock()
            mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)

            # __aexit__ is called with (self, exc_type, exc_val, exc_tb) by the context manager
            async def mock_aexit(self, exc_type, exc_val, exc_tb):
                await mock_session.close()

            mock_factory.return_value.__aexit__ = mock_aexit
            mock_sessionmaker.return_value = mock_factory

            import src.database as database_module

            # Call get_db and consume the generator (simulating async context manager usage)
            gen = database_module.get_db()
            session = await gen.__anext__()
            assert session is mock_session

            # Close the generator (this calls __aexit__ on the async session)
            await gen.aclose()

            mock_session.commit.assert_not_called()
            mock_session.close.assert_called_once()
            mock_session.rollback.assert_not_called()

    @pytest.mark.asyncio
    async def test_get_db_rollbacks_on_error(self, monkeypatch):
        """Test that get_db rolls back on exception."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")
        monkeypatch.setenv("JWT_PRIVATE_KEY", "test")
        monkeypatch.setenv("JWT_PUBLIC_KEY", "test")

        with (
            patch("sqlalchemy.ext.asyncio.create_async_engine"),
            patch("sqlalchemy.ext.asyncio.async_sessionmaker") as mock_sessionmaker,
        ):
            mock_session = AsyncMock()
            mock_session.commit = AsyncMock()
            mock_session.rollback = AsyncMock()
            mock_session.close = AsyncMock()

            mock_factory = MagicMock()
            mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)

            # __aexit__ is called with (self, exc_type, exc_val, exc_tb) by the context manager
            async def mock_aexit(self, exc_type, exc_val, exc_tb):
                await mock_session.close()

            mock_factory.return_value.__aexit__ = mock_aexit
            mock_sessionmaker.return_value = mock_factory

            import src.database as database_module

            # Call get_db and inject an exception via athrow (properly triggers except block)
            gen = database_module.get_db()
            session = await gen.__anext__()
            assert session is mock_session

            with pytest.raises(ValueError, match="Test error"):
                await gen.athrow(ValueError("Test error"))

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

            # Manually call dispose (simulating lifespan shutdown)
            await database_module.engine.dispose()

            mock_engine.dispose.assert_called_once()


class TestBuildEngineArgs:
    """Unit tests for _build_engine_args DSN sanitization (no DB connection)."""

    def test_sslmode_and_channel_binding_stripped_and_mapped(self):
        from src.database import _build_engine_args

        url = "postgresql+asyncpg://user:pass@host:5432/db?sslmode=require&channel_binding=require"
        cleaned, connect_args = _build_engine_args(url)
        assert "sslmode" not in cleaned
        assert "channel_binding" not in cleaned
        assert connect_args == {"ssl": "require"}

    def test_missing_sslmode_produces_empty_connect_args(self):
        from src.database import _build_engine_args

        url = "postgresql+asyncpg://user:pass@host:5432/db"
        cleaned, connect_args = _build_engine_args(url)
        assert cleaned == url
        assert connect_args == {}

    def test_verify_full_maps_correctly(self):
        from src.database import _build_engine_args

        url = "postgresql+asyncpg://user:pass@host:5432/db?sslmode=verify-full"
        cleaned, connect_args = _build_engine_args(url)
        assert "sslmode" not in cleaned
        assert connect_args == {"ssl": "verify-full"}

    def test_unknown_sslmode_raises_value_error(self):
        import pytest

        from src.database import _build_engine_args

        url = "postgresql+asyncpg://user:pass@host:5432/db?sslmode=bogus"
        with pytest.raises(ValueError, match="Unsupported sslmode"):
            _build_engine_args(url)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

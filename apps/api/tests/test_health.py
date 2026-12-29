"""
Unit tests for API health check endpoint and database connectivity status.
"""

import logging
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from src.database import get_db
from src.main import create_app


@pytest.fixture
def client():
    app = create_app()
    return TestClient(app)


def test_health_check_database_healthy(client):
    """Test health check returns healthy when database execution succeeds."""
    mock_db = AsyncMock()
    mock_db.execute.return_value = True

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["database"] == "healthy"
        assert "version" in data
    finally:
        app.dependency_overrides.clear()


def test_health_check_database_unhealthy(client):
    """Test health check returns 503 and unhealthy status when database execution fails."""
    mock_db = AsyncMock()
    mock_db.execute.side_effect = Exception("Database connection failed")

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.get("/health")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "unhealthy"
        assert data["database"] == "unhealthy"
        assert "version" in data
    finally:
        app.dependency_overrides.clear()


def test_health_check_logs_exception_on_failure(client, caplog):
    """Verify that the diagnostic logger.exception call is emitted on DB failure."""
    mock_db = AsyncMock()
    mock_db.execute.side_effect = RuntimeError("boom")

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    with caplog.at_level(logging.ERROR, logger="src.main"):
        try:
            client.get("/health")
        finally:
            app.dependency_overrides.clear()

    assert any("Database health check failed" in record.message for record in caplog.records)

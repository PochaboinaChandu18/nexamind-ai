"""
Unit tests for authentication endpoints.
Tests cookie-based refresh token flow and security features.
"""

from datetime import UTC
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from src.database import get_db
from src.main import create_app
from src.routers.auth import REFRESH_COOKIE_NAME


@pytest.fixture
def client():
    app = create_app()
    return TestClient(app)


def test_register_sets_refresh_cookie(client):
    """Test that register endpoint sets refresh token in HttpOnly cookie."""
    from tests.test_auth_data import register_payload

    mock_db = AsyncMock()
    app = client.app

    # Mock user not exists (no existing user)
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result

    # Mock flush to set user.id
    mock_db.flush = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    # Mock token generation and hashing
    with patch("src.routers.auth.hash_password", return_value="hashed_password"):
        with patch("src.routers.auth.create_access_token", return_value="test-access-token"):
            with patch(
                "src.routers.auth.generate_opaque_refresh_token", return_value="test-refresh-token"
            ):
                with patch(
                    "src.routers.auth.hash_refresh_token", return_value="hashed_refresh_token"
                ):
                    with patch("src.routers.auth.uuid.uuid4", return_value="test-uuid"):
                        with patch("src.routers.auth.settings") as mock_settings:
                            mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                            mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
                            try:
                                response = client.post(
                                    "/api/v1/auth/register",
                                    json=register_payload,
                                    headers={"Origin": "http://localhost:5173"},
                                )

                                # Access token returned in response
                                assert response.status_code == 201
                                assert "access_token" in response.json()

                                # Refresh token should be in cookie (not in response body)
                                assert REFRESH_COOKIE_NAME in response.cookies
                            finally:
                                app.dependency_overrides.clear()


def test_login_sets_refresh_cookie(client):
    """Test that login endpoint sets refresh token in HttpOnly cookie."""
    from tests.test_auth_data import existing_user, login_payload

    mock_db = AsyncMock()
    app = client.app

    # Simulate existing user found
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = existing_user
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    # Mock token generation and hashing
    with patch("src.routers.auth.verify_password", return_value=True):
        with patch("src.routers.auth.create_access_token", return_value="test-access-token"):
            with patch(
                "src.routers.auth.generate_opaque_refresh_token", return_value="test-refresh-token"
            ):
                with patch(
                    "src.routers.auth.hash_refresh_token", return_value="hashed_refresh_token"
                ):
                    with patch("src.routers.auth.uuid.uuid4", return_value="test-uuid"):
                        with patch("src.routers.auth.datetime", autospec=True):
                            with patch("src.routers.auth.settings") as mock_settings:
                                mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                                mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                                mock_settings.CORS_ORIGINS = ["http://localhost:5173"]

                                try:
                                    response = client.post(
                                        "/api/v1/auth/login",
                                        json=login_payload,
                                        headers={"Origin": "http://localhost:5173"},
                                    )

                                    # Access token returned in response
                                    assert response.status_code == 200
                                    assert "access_token" in response.json()

                                    # Refresh token should be in cookie (not in response body)
                                    assert REFRESH_COOKIE_NAME in response.cookies
                                finally:
                                    app.dependency_overrides.clear()


def test_refresh_token_from_cookie(client):
    """Test that refresh endpoint reads token from HttpOnly cookie."""
    client.cookies.set(REFRESH_COOKIE_NAME, "valid-refresh-token")

    from datetime import datetime, timedelta
    from uuid import uuid4

    from tests.test_auth_data import existing_user

    mock_db = AsyncMock()
    app = client.app

    mock_token_record = MagicMock()
    mock_token_record.token_hash = "hashed_valid-refresh-token"
    mock_token_record.revoked_at = None
    mock_token_record.family_id = str(uuid4())
    mock_token_record.expires_at = datetime.now(UTC) + timedelta(days=7)
    mock_token_record.user_id = existing_user.id

    # Mock for token lookup (first execute call)
    mock_token_result = MagicMock()
    mock_token_result.scalar_one_or_none.return_value = mock_token_record

    # Mock for user lookup (second execute call)
    mock_user_result = MagicMock()
    mock_user_result.scalar_one_or_none.return_value = existing_user

    # Configure execute to return different results based on call order
    mock_db.execute.side_effect = [mock_token_result, mock_user_result]
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.create_access_token", return_value="new-access-token"):
        with patch(
            "src.routers.auth.generate_opaque_refresh_token", return_value="new-refresh-token"
        ):
            with patch(
                "src.routers.auth.hash_refresh_token",
                side_effect=lambda x: "hashed_" + x if not x.startswith("hashed_") else x,
            ):
                with patch("src.routers.auth.uuid.uuid4", return_value="new-uuid"):
                    with patch("src.routers.auth.settings") as mock_settings:
                        mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                        mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                        mock_settings.CORS_ORIGINS = ["http://localhost:5173"]

                        try:
                            response = client.post(
                                "/api/v1/auth/refresh", headers={"Origin": "http://localhost:5173"}
                            )

                            # Should succeed with cookie
                            assert response.status_code == 200
                            data = response.json()
                            assert "access_token" in data
                            # New refresh token should be set in cookie
                            assert REFRESH_COOKIE_NAME in response.cookies
                        finally:
                            app.dependency_overrides.clear()


def test_logout_uses_cookie(client):
    """Test that logout reads refresh token from cookie, not JSON body."""
    client.cookies.set(REFRESH_COOKIE_NAME, "test-token")

    mock_db = AsyncMock()
    app = client.app

    # Mock token record found and not revoked
    from uuid import uuid4

    mock_token_record = MagicMock()
    mock_token_record.revoked_at = None
    mock_token_record.family_id = str(uuid4())
    mock_token_record.user_id = uuid4()

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_token_record
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.hash_refresh_token", side_effect=lambda x: "hashed_" + x):
        with patch("src.routers.auth.settings") as mock_settings:
            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
            try:
                response = client.post(
                    "/api/v1/auth/logout", headers={"Origin": "http://localhost:5173"}
                )

                assert response.status_code == 200
            finally:
                app.dependency_overrides.clear()


def test_access_token_not_in_response_body_after_login(client):
    """Security test: refresh token should NOT be in JSON response body."""
    from tests.test_auth_data import existing_user, login_payload

    mock_db = AsyncMock()
    app = client.app

    # Simulate existing user found
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = existing_user
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    # Mock token generation and hashing
    with patch("src.routers.auth.verify_password", return_value=True):
        with patch("src.routers.auth.create_access_token", return_value="test-access-token"):
            with patch(
                "src.routers.auth.generate_opaque_refresh_token", return_value="test-refresh-token"
            ):
                with patch(
                    "src.routers.auth.hash_refresh_token", return_value="hashed_refresh_token"
                ):
                    with patch("src.routers.auth.uuid.uuid4", return_value="test-uuid"):
                        with patch("src.routers.auth.datetime", autospec=True):
                            with patch("src.routers.auth.settings") as mock_settings:
                                mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                                mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                                mock_settings.CORS_ORIGINS = ["http://localhost:5173"]

                                try:
                                    response = client.post(
                                        "/api/v1/auth/login",
                                        json=login_payload,
                                        headers={"Origin": "http://localhost:5173"},
                                    )
                                    data = response.json()

                                    # Verify no refresh_token in response body
                                    assert "refresh_token" not in data
                                finally:
                                    app.dependency_overrides.clear()


# ============================================================================
# Origin Validation Tests
# ============================================================================


def test_register_rejects_missing_origin(client):
    """Test that register rejects requests without Origin header."""
    from tests.test_auth_data import register_payload

    mock_db = AsyncMock()
    app = client.app
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    mock_db.flush = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.hash_password", return_value="hashed_password"):
        with patch("src.routers.auth.settings") as mock_settings:
            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
            try:
                # Post without Origin header
                response = client.post("/api/v1/auth/register", json=register_payload)
                assert response.status_code == 403
                assert "Origin" in response.json()["detail"]
            finally:
                app.dependency_overrides.clear()


def test_register_rejects_null_origin(client):
    """Test that register rejects Origin: null header."""
    from tests.test_auth_data import register_payload

    mock_db = AsyncMock()
    app = client.app
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    mock_db.flush = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.hash_password", return_value="hashed_password"):
        with patch("src.routers.auth.settings") as mock_settings:
            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
            try:
                response = client.post(
                    "/api/v1/auth/register", json=register_payload, headers={"Origin": "null"}
                )
                assert response.status_code == 403
                assert (
                    "null" in response.json()["detail"].lower()
                    or "not allowed" in response.json()["detail"].lower()
                )
            finally:
                app.dependency_overrides.clear()


def test_register_rejects_untrusted_origin(client):
    """Test that register rejects Origin not in allowed list."""
    from tests.test_auth_data import register_payload

    mock_db = AsyncMock()
    app = client.app
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    mock_db.flush = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.hash_password", return_value="hashed_password"):
        with patch("src.routers.auth.settings") as mock_settings:
            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
            try:
                response = client.post(
                    "/api/v1/auth/register",
                    json=register_payload,
                    headers={"Origin": "https://evil.com"},
                )
                assert response.status_code == 403
                assert (
                    "not allowed" in response.json()["detail"].lower()
                    or "invalid" in response.json()["detail"].lower()
                )
            finally:
                app.dependency_overrides.clear()


def test_register_accepts_valid_origin(client):
    """Test that register accepts Origin in allowed list."""
    from tests.test_auth_data import register_payload

    mock_db = AsyncMock()
    app = client.app
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    mock_db.flush = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.hash_password", return_value="hashed_password"):
        with patch("src.routers.auth.create_access_token", return_value="test-access-token"):
            with patch(
                "src.routers.auth.generate_opaque_refresh_token", return_value="test-refresh-token"
            ):
                with patch(
                    "src.routers.auth.hash_refresh_token", return_value="hashed_refresh_token"
                ):
                    with patch("src.routers.auth.uuid.uuid4", return_value="test-uuid"):
                        with patch("src.routers.auth.settings") as mock_settings:
                            mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                            mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]

                            try:
                                response = client.post(
                                    "/api/v1/auth/register",
                                    json=register_payload,
                                    headers={"Origin": "http://localhost:5173"},
                                )
                                assert response.status_code == 201
                            finally:
                                app.dependency_overrides.clear()


def test_login_rejects_missing_origin(client):
    """Test that login rejects requests without Origin header."""
    from tests.test_auth_data import existing_user, login_payload

    mock_db = AsyncMock()
    app = client.app
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = existing_user
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.verify_password", return_value=True):
        with patch("src.routers.auth.settings") as mock_settings:
            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
            try:
                response = client.post("/api/v1/auth/login", json=login_payload)
                assert response.status_code == 403
            finally:
                app.dependency_overrides.clear()


def test_login_rejects_null_origin(client):
    """Test that login rejects Origin: null header."""
    from tests.test_auth_data import login_payload

    with patch("src.routers.auth.settings") as mock_settings:
        mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
        response = client.post("/api/v1/auth/login", json=login_payload, headers={"Origin": "null"})
        assert response.status_code == 403


def test_login_accepts_valid_origin(client):
    """Test that login accepts Origin in allowed list."""
    from tests.test_auth_data import existing_user, login_payload

    mock_db = AsyncMock()
    app = client.app
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = existing_user
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.verify_password", return_value=True):
        with patch("src.routers.auth.create_access_token", return_value="test-access-token"):
            with patch(
                "src.routers.auth.generate_opaque_refresh_token", return_value="test-refresh-token"
            ):
                with patch(
                    "src.routers.auth.hash_refresh_token", return_value="hashed_refresh_token"
                ):
                    with patch("src.routers.auth.uuid.uuid4", return_value="test-uuid"):
                        with patch("src.routers.auth.settings") as mock_settings:
                            mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                            mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]

                            try:
                                response = client.post(
                                    "/api/v1/auth/login",
                                    json=login_payload,
                                    headers={"Origin": "http://localhost:5173"},
                                )
                                assert response.status_code == 200
                            finally:
                                app.dependency_overrides.clear()


def test_refresh_rejects_missing_origin(client):
    """Test that refresh rejects requests without Origin header."""
    from datetime import datetime, timedelta
    from uuid import uuid4

    from tests.test_auth_data import existing_user

    client.cookies.set(REFRESH_COOKIE_NAME, "valid-refresh-token")

    mock_db = AsyncMock()
    app = client.app

    mock_token_record = MagicMock()
    mock_token_record.token_hash = "hashed_valid-refresh-token"
    mock_token_record.revoked_at = None
    mock_token_record.family_id = str(uuid4())
    mock_token_record.expires_at = datetime.now(UTC) + timedelta(days=7)
    mock_token_record.user_id = existing_user.id

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_token_record
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.create_access_token", return_value="new-access-token"):
        with patch(
            "src.routers.auth.generate_opaque_refresh_token", return_value="new-refresh-token"
        ):
            with patch(
                "src.routers.auth.hash_refresh_token",
                side_effect=lambda x: "hashed_" + x if not x.startswith("hashed_") else x,
            ):
                with patch("src.routers.auth.uuid.uuid4", return_value="new-uuid"):
                    with patch("src.routers.auth.settings") as mock_settings:
                        mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                        mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                        mock_settings.CORS_ORIGINS = ["http://localhost:5173"]

                        try:
                            response = client.post("/api/v1/auth/refresh")
                            assert response.status_code == 403
                        finally:
                            app.dependency_overrides.clear()


def test_refresh_rejects_null_origin(client):
    """Test that refresh rejects Origin: null header."""
    from datetime import datetime, timedelta
    from uuid import uuid4

    from tests.test_auth_data import existing_user

    client.cookies.set(REFRESH_COOKIE_NAME, "valid-refresh-token")

    mock_db = AsyncMock()
    app = client.app

    mock_token_record = MagicMock()
    mock_token_record.token_hash = "hashed_valid-refresh-token"
    mock_token_record.revoked_at = None
    mock_token_record.family_id = str(uuid4())
    mock_token_record.expires_at = datetime.now(UTC) + timedelta(days=7)
    mock_token_record.user_id = existing_user.id

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_token_record
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.create_access_token", return_value="new-access-token"):
        with patch(
            "src.routers.auth.generate_opaque_refresh_token", return_value="new-refresh-token"
        ):
            with patch(
                "src.routers.auth.hash_refresh_token",
                side_effect=lambda x: "hashed_" + x if not x.startswith("hashed_") else x,
            ):
                with patch("src.routers.auth.uuid.uuid4", return_value="new-uuid"):
                    with patch("src.routers.auth.settings") as mock_settings:
                        mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                        mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                        mock_settings.CORS_ORIGINS = ["http://localhost:5173"]

                        try:
                            response = client.post(
                                "/api/v1/auth/refresh", headers={"Origin": "null"}
                            )
                            assert response.status_code == 403
                        finally:
                            app.dependency_overrides.clear()


def test_refresh_accepts_valid_origin(client):
    """Test that refresh accepts Origin in allowed list."""
    from datetime import datetime, timedelta
    from uuid import uuid4

    from tests.test_auth_data import existing_user

    client.cookies.set(REFRESH_COOKIE_NAME, "valid-refresh-token")

    mock_db = AsyncMock()
    app = client.app

    mock_token_record = MagicMock()
    mock_token_record.token_hash = "hashed_valid-refresh-token"
    mock_token_record.revoked_at = None
    mock_token_record.family_id = str(uuid4())
    mock_token_record.expires_at = datetime.now(UTC) + timedelta(days=7)
    mock_token_record.user_id = existing_user.id

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_token_record
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.create_access_token", return_value="new-access-token"):
        with patch(
            "src.routers.auth.generate_opaque_refresh_token", return_value="new-refresh-token"
        ):
            with patch(
                "src.routers.auth.hash_refresh_token",
                side_effect=lambda x: "hashed_" + x if not x.startswith("hashed_") else x,
            ):
                with patch("src.routers.auth.uuid.uuid4", return_value="new-uuid"):
                    with patch("src.routers.auth.settings") as mock_settings:
                        mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                        mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                        mock_settings.CORS_ORIGINS = ["http://localhost:5173"]

                        try:
                            response = client.post(
                                "/api/v1/auth/refresh", headers={"Origin": "http://localhost:5173"}
                            )
                            assert response.status_code == 200
                        finally:
                            app.dependency_overrides.clear()


def test_logout_rejects_missing_origin(client):
    """Test that logout rejects requests without Origin header."""
    from uuid import uuid4

    client.cookies.set(REFRESH_COOKIE_NAME, "test-token")

    mock_db = AsyncMock()
    app = client.app

    mock_token_record = MagicMock()
    mock_token_record.revoked_at = None
    mock_token_record.family_id = str(uuid4())
    mock_token_record.user_id = uuid4()

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_token_record
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.hash_refresh_token", side_effect=lambda x: "hashed_" + x):
        with patch("src.routers.auth.settings") as mock_settings:
            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
            try:
                response = client.post("/api/v1/auth/logout")
                assert response.status_code == 403
            finally:
                app.dependency_overrides.clear()


def test_logout_rejects_null_origin(client):
    """Test that logout rejects Origin: null header."""
    from uuid import uuid4

    client.cookies.set(REFRESH_COOKIE_NAME, "test-token")

    mock_db = AsyncMock()
    app = client.app

    mock_token_record = MagicMock()
    mock_token_record.revoked_at = None
    mock_token_record.family_id = str(uuid4())
    mock_token_record.user_id = uuid4()

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_token_record
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.hash_refresh_token", side_effect=lambda x: "hashed_" + x):
        with patch("src.routers.auth.settings") as mock_settings:
            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
            try:
                response = client.post("/api/v1/auth/logout", headers={"Origin": "null"})
                assert response.status_code == 403
            finally:
                app.dependency_overrides.clear()


def test_logout_accepts_valid_origin(client):
    """Test that logout accepts Origin in allowed list."""
    from uuid import uuid4

    client.cookies.set(REFRESH_COOKIE_NAME, "test-token")

    mock_db = AsyncMock()
    app = client.app

    mock_token_record = MagicMock()
    mock_token_record.revoked_at = None
    mock_token_record.family_id = str(uuid4())
    mock_token_record.user_id = uuid4()

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_token_record
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.hash_refresh_token", side_effect=lambda x: "hashed_" + x):
        with patch("src.routers.auth.settings") as mock_settings:
            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
            try:
                response = client.post(
                    "/api/v1/auth/logout", headers={"Origin": "http://localhost:5173"}
                )
                assert response.status_code == 200
            finally:
                app.dependency_overrides.clear()


def test_login_rejects_untrusted_origin(client):
    """Test that login rejects Origin not in allowed list."""
    from tests.test_auth_data import login_payload

    with patch("src.routers.auth.settings") as mock_settings:
        mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
        response = client.post(
            "/api/v1/auth/login", json=login_payload, headers={"Origin": "https://evil.com"}
        )
        assert response.status_code == 403
        assert "not allowed" in response.json()["detail"].lower()


def test_refresh_rejects_untrusted_origin(client):
    """Test that refresh rejects Origin not in allowed list."""
    client.cookies.set(REFRESH_COOKIE_NAME, "valid-refresh-token")

    with patch("src.routers.auth.settings") as mock_settings:
        mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
        response = client.post("/api/v1/auth/refresh", headers={"Origin": "https://evil.com"})
        assert response.status_code == 403


def test_logout_rejects_untrusted_origin(client):
    """Test that logout rejects Origin not in allowed list."""
    client.cookies.set(REFRESH_COOKIE_NAME, "test-token")

    with patch("src.routers.auth.settings") as mock_settings:
        mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
        response = client.post("/api/v1/auth/logout", headers={"Origin": "https://evil.com"})
        assert response.status_code == 403


# ============================================================================
# Security: Refresh Token Response Safety Tests
# ============================================================================


def test_register_refresh_token_not_in_json_response(client):
    """Security test: refresh token should NOT be in JSON response body after register."""
    from tests.test_auth_data import register_payload

    mock_db = AsyncMock()
    app = client.app
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    mock_db.flush = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.hash_password", return_value="hashed_password"):
        with patch("src.routers.auth.create_access_token", return_value="test-access-token"):
            with patch(
                "src.routers.auth.generate_opaque_refresh_token", return_value="test-refresh-token"
            ):
                with patch(
                    "src.routers.auth.hash_refresh_token", return_value="hashed_refresh_token"
                ):
                    with patch("src.routers.auth.uuid.uuid4", return_value="test-uuid"):
                        with patch("src.routers.auth.settings") as mock_settings:
                            mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                            mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
                            try:
                                response = client.post(
                                    "/api/v1/auth/register",
                                    json=register_payload,
                                    headers={"Origin": "http://localhost:5173"},
                                )
                                data = response.json()

                                # Verify no refresh_token in response body
                                assert "refresh_token" not in data
                                assert "access_token" in data
                            finally:
                                app.dependency_overrides.clear()


def test_login_refresh_token_not_in_json_response(client):
    """Security test: refresh token should NOT be in JSON response body after login."""
    from tests.test_auth_data import existing_user, login_payload

    mock_db = AsyncMock()
    app = client.app
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = existing_user
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.verify_password", return_value=True):
        with patch("src.routers.auth.create_access_token", return_value="test-access-token"):
            with patch(
                "src.routers.auth.generate_opaque_refresh_token", return_value="test-refresh-token"
            ):
                with patch(
                    "src.routers.auth.hash_refresh_token", return_value="hashed_refresh_token"
                ):
                    with patch("src.routers.auth.uuid.uuid4", return_value="test-uuid"):
                        with patch("src.routers.auth.settings") as mock_settings:
                            mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                            mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
                            try:
                                response = client.post(
                                    "/api/v1/auth/login",
                                    json=login_payload,
                                    headers={"Origin": "http://localhost:5173"},
                                )
                                data = response.json()

                                # Verify no refresh_token in response body
                                assert "refresh_token" not in data
                                assert "access_token" in data
                            finally:
                                app.dependency_overrides.clear()


def test_refresh_endpoint_refresh_token_not_in_json_response(client):
    """Security test: refresh token should NOT be in JSON response body after refresh."""
    from datetime import datetime, timedelta
    from uuid import uuid4

    from tests.test_auth_data import existing_user

    client.cookies.set(REFRESH_COOKIE_NAME, "valid-refresh-token")

    mock_db = AsyncMock()
    app = client.app

    mock_token_record = MagicMock()
    mock_token_record.token_hash = "hashed_valid-refresh-token"
    mock_token_record.revoked_at = None
    mock_token_record.family_id = str(uuid4())
    mock_token_record.expires_at = datetime.now(UTC) + timedelta(days=7)
    mock_token_record.user_id = existing_user.id

    # Mock for token lookup (first execute call)
    mock_token_result = MagicMock()
    mock_token_result.scalar_one_or_none.return_value = mock_token_record

    # Mock for user lookup (second execute call)
    mock_user_result = MagicMock()
    mock_user_result.scalar_one_or_none.return_value = existing_user

    # Configure execute to return different results based on call order
    mock_db.execute.side_effect = [mock_token_result, mock_user_result]
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.create_access_token", return_value="new-access-token"):
        with patch(
            "src.routers.auth.generate_opaque_refresh_token", return_value="new-refresh-token"
        ):
            with patch(
                "src.routers.auth.hash_refresh_token",
                side_effect=lambda x: "hashed_" + x if not x.startswith("hashed_") else x,
            ):
                with patch("src.routers.auth.uuid.uuid4", return_value="new-uuid"):
                    with patch("src.routers.auth.settings") as mock_settings:
                        mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                        mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                        mock_settings.CORS_ORIGINS = ["http://localhost:5173"]

                        try:
                            response = client.post(
                                "/api/v1/auth/refresh", headers={"Origin": "http://localhost:5173"}
                            )
                            assert response.status_code == 200
                            data = response.json()

                            # Verify no refresh_token in response body
                            assert "refresh_token" not in data, (
                                "Refresh token should not be in JSON response body"
                            )
                            assert "access_token" in data, (
                                "Access token should be in JSON response body"
                            )

                            # Verify refresh token is in cookie
                            assert REFRESH_COOKIE_NAME in response.cookies
                        finally:
                            app.dependency_overrides.clear()


def test_refresh_token_attributes(client):
    """Test that refresh token cookie has correct security attributes."""
    from tests.test_auth_data import existing_user, login_payload

    mock_db = AsyncMock()
    app = client.app
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = existing_user
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.verify_password", return_value=True):
        with patch("src.routers.auth.create_access_token", return_value="test-access-token"):
            with patch(
                "src.routers.auth.generate_opaque_refresh_token", return_value="test-refresh-token"
            ):
                with patch(
                    "src.routers.auth.hash_refresh_token", return_value="hashed_refresh_token"
                ):
                    with patch("src.routers.auth.uuid.uuid4", return_value="test-uuid"):
                        with patch("src.routers.auth.settings") as mock_settings:
                            mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                            mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
                            try:
                                response = client.post(
                                    "/api/v1/auth/login",
                                    json=login_payload,
                                    headers={"Origin": "http://localhost:5173"},
                                )

                                # Check cookie exists
                                assert REFRESH_COOKIE_NAME in response.cookies

                                # Get the cookie value
                                cookie = response.cookies.get(REFRESH_COOKIE_NAME)
                                assert cookie == "test-refresh-token"

                                # Check cookie attributes via Set-Cookie header
                                cookie_header = response.headers.get("set-cookie", "")

                                # HttpOnly - should be present
                                assert "HttpOnly" in cookie_header, (
                                    "Set-Cookie header should contain HttpOnly"
                                )

                                # Secure - should be present for HTTPS
                                assert "Secure" in cookie_header, (
                                    "Set-Cookie header should contain Secure"
                                )

                                # SameSite=none - required for cross-site usage with Secure (case-insensitive check per RFC 6265)
                                assert "SameSite=none" in cookie_header, (
                                    "Set-Cookie header should contain SameSite=none"
                                )

                                # Path=/api/v1
                                assert "Path=/api/v1" in cookie_header, (
                                    "Set-Cookie header should contain Path=/api/v1"
                                )

                                # Max-Age=604800 (7 days)
                                assert "Max-Age=604800" in cookie_header, (
                                    "Set-Cookie header should contain Max-Age=604800"
                                )
                            finally:
                                app.dependency_overrides.clear()


def test_refresh_cookie_max_age(client):
    """Test that refresh cookie has the expected max_age."""
    from tests.test_auth_data import existing_user, login_payload

    mock_db = AsyncMock()
    app = client.app
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = existing_user
    mock_db.execute.return_value = mock_result
    mock_db.commit = AsyncMock()

    # Mock add to prevent RuntimeWarnings
    mock_db.add = MagicMock()

    app.dependency_overrides[get_db] = lambda: mock_db

    with patch("src.routers.auth.verify_password", return_value=True):
        with patch("src.routers.auth.create_access_token", return_value="test-access-token"):
            with patch(
                "src.routers.auth.generate_opaque_refresh_token", return_value="test-refresh-token"
            ):
                with patch(
                    "src.routers.auth.hash_refresh_token", return_value="hashed_refresh_token"
                ):
                    with patch("src.routers.auth.uuid.uuid4", return_value="test-uuid"):
                        with patch("src.routers.auth.settings") as mock_settings:
                            mock_settings.REFRESH_TOKEN_EXPIRE_DAYS = 7
                            mock_settings.ACCESS_TOKEN_EXPIRE_MINUTES = 15
                            mock_settings.CORS_ORIGINS = ["http://localhost:5173"]
                            try:
                                response = client.post(
                                    "/api/v1/auth/login",
                                    json=login_payload,
                                    headers={"Origin": "http://localhost:5173"},
                                )

                                # Cookie should be set with proper max_age (7 days = 604800 seconds)

                                assert REFRESH_COOKIE_NAME in response.cookies

                                # Verify max_age from Set-Cookie header
                                cookie_header = response.headers.get("set-cookie", "")
                                assert "Max-Age=604800" in cookie_header, (
                                    f"Set-Cookie header should contain Max-Age=604800, got: {cookie_header}"
                                )
                            finally:
                                app.dependency_overrides.clear()

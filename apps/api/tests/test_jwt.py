"""
Unit tests for JWT token creation, verification, and decoding.
"""

from datetime import timedelta

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from src.utils.jwt import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_opaque_refresh_token,
    hash_refresh_token,
    verify_token,
)


@pytest.fixture(autouse=True)
def setup_test_keys(monkeypatch):
    """Generate a temporary RSA key pair for testing RS256 JWT tokens."""
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")

    public_pem = (
        private_key.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("utf-8")
    )

    monkeypatch.setenv("JWT_PRIVATE_KEY", private_pem)
    monkeypatch.setenv("JWT_PUBLIC_KEY", public_pem)
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")

    # Reload settings module so new keys take effect
    import src.config

    monkeypatch.setattr(src.config.settings, "JWT_PRIVATE_KEY", private_pem)
    monkeypatch.setattr(src.config.settings, "JWT_PUBLIC_KEY", public_pem)


def test_create_and_verify_access_token():
    """Test creating and verifying a valid access token."""
    payload = {"sub": "user-123", "email": "user@example.com"}
    token = create_access_token(payload)

    verified_payload = verify_token(token, token_type="access")
    assert verified_payload is not None
    assert verified_payload["sub"] == "user-123"
    assert verified_payload["email"] == "user@example.com"
    assert verified_payload["type"] == "access"
    assert "exp" in verified_payload


def test_create_and_verify_refresh_token():
    """Test creating and verifying a valid refresh token."""
    payload = {"sub": "user-123", "email": "user@example.com"}
    token = create_refresh_token(payload)

    verified_payload = verify_token(token, token_type="refresh")
    assert verified_payload is not None
    assert verified_payload["sub"] == "user-123"
    assert verified_payload["type"] == "refresh"


def test_verify_wrong_token_type():
    """Test verifying an access token as a refresh token fails."""
    payload = {"sub": "user-123"}
    access_token = create_access_token(payload)

    # Trying to verify access token as refresh token should return None
    assert verify_token(access_token, token_type="refresh") is None


def test_verify_expired_token():
    """Test verifying an expired token fails."""
    payload = {"sub": "user-123"}
    # Expired token (delta of -1 minute)
    token = create_access_token(payload, expires_delta=timedelta(minutes=-1))

    assert verify_token(token, token_type="access") is None


def test_decode_token_unverified_exp():
    """Test decoding an expired token without verifying expiration succeeds."""
    payload = {"sub": "user-123"}
    token = create_access_token(payload, expires_delta=timedelta(minutes=-1))

    decoded = decode_token(token)
    assert decoded is not None
    assert decoded["sub"] == "user-123"


def test_opaque_refresh_token_generation_and_hashing():
    """Test generating and hashing an opaque refresh token."""
    raw_token = generate_opaque_refresh_token()
    assert isinstance(raw_token, str)
    assert len(raw_token) > 0

    token_hash = hash_refresh_token(raw_token)
    assert isinstance(token_hash, str)
    assert len(token_hash) == 64  # SHA-256 hex digest length

    # Verify deterministic hashing
    assert hash_refresh_token(raw_token) == token_hash

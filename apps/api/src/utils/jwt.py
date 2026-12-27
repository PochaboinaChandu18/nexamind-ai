"""
JWT token creation and verification utilities.
Implements RS256 asymmetric signing using RSA keys from settings,
and opaque refresh token generation with SHA-256 hashing.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from jose import jwt
from jose.exceptions import JWTError

from ..config import settings


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a short-lived access token (JWT) using RS256."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "type": "access"})
    encoded_jwt: Any = jwt.encode(
        to_encode, settings.JWT_PRIVATE_KEY, algorithm=settings.JWT_ALGORITHM
    )
    assert isinstance(encoded_jwt, str), "jwt.encode must return a string"
    return encoded_jwt


def create_refresh_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """
    DEPRECATED / LEGACY: Create a long-lived JWT refresh token using RS256.
    Superceded by stateful opaque refresh tokens (generate_opaque_refresh_token).
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt: Any = jwt.encode(
        to_encode, settings.JWT_PRIVATE_KEY, algorithm=settings.JWT_ALGORITHM
    )
    assert isinstance(encoded_jwt, str), "jwt.encode must return a string"
    return encoded_jwt


def verify_token(token: str, token_type: str = "access") -> dict | None:
    """
    Verify a JWT token and return its payload if valid.
    Returns None if token is invalid, expired, or wrong type.
    """
    try:
        payload: Any = jwt.decode(
            token, settings.JWT_PUBLIC_KEY, algorithms=[settings.JWT_ALGORITHM]
        )
        if not isinstance(payload, dict):
            return None
        if payload.get("type") != token_type:
            return None
        return payload
    except JWTError:
        return None


def decode_token(token: str) -> dict | None:
    """
    Decode a JWT token without verifying expiration (for refresh token inspection).
    Returns None if token is invalid.
    """
    try:
        payload: Any = jwt.decode(
            token,
            settings.JWT_PUBLIC_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"verify_exp": False},
        )
        if not isinstance(payload, dict):
            return None
        return payload
    except JWTError:
        return None


def generate_opaque_refresh_token() -> str:
    """
    Generate a cryptographically secure random opaque refresh token.
    Uses secrets.token_urlsafe(32) for high entropy (256 bits).
    """
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    """
    Compute the SHA-256 digest of an opaque refresh token.
    Only the resulting 64-character hex digest is stored in the database.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

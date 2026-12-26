"""
Authentication schemas for request validation.
Ensures compliance with security constraints like password byte-length limits.
"""

from fastapi import HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field, field_validator


def validate_origin_header(origin: str | None, allowed_origins: list[str]) -> str:
    """
    Validate Origin header against allowed origins.

    SECURITY: Rejects missing (None/empty), null, or untrusted origins.
    Origin header is required for cross-site request protection.

    Args:
        origin: The Origin header value from the request
        allowed_origins: List of allowed origin URLs

    Returns:
        The validated origin string

    Raises:
        ValueError: If origin is missing, null, or not in allowed list
    """
    # Reject missing/None/null origins
    if origin is None or origin == "":
        raise ValueError("Origin header is required for authentication requests")

    # Reject "null" origin (sent by browsers for privacy-sensitive contexts)
    if origin.lower() == "null":
        raise ValueError("Origin 'null' is not allowed for authentication requests")

    # Reject untrusted origins (exact match only, no wildcard/substring)
    if origin not in allowed_origins:
        raise ValueError(f"Origin '{origin}' is not allowed")

    return origin


def require_valid_origin(request: Request, allowed_origins: list[str]) -> str:
    """
    FastAPI dependency that validates Origin header on requests.

    Args:
        request: FastAPI Request object
        allowed_origins: List of allowed origin URLs

    Returns:
        The validated origin string

    Raises:
        HTTPException: 403 if origin is missing, null, or not allowed
    """
    origin = request.headers.get("origin")
    try:
        return validate_origin_header(origin, allowed_origins)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e)) from None


class AuthBase(BaseModel):
    email: EmailStr
    # Bcrypt limit is 72 bytes. We enforce max 72 bytes length.
    # A character can be up to 4 bytes in UTF-8.
    # To be safe, we set a reasonable character limit or enforce byte length validation.
    password: str = Field(..., min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def validate_password_length(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 bytes in UTF-8 encoding")
        return v


class RegisterRequest(AuthBase):
    name: str | None = Field(None, min_length=1, max_length=100)


class LoginRequest(AuthBase):
    # Overriding min_length to allow existing users to login if they had shorter passwords
    # but still enforcing the 72 byte limit.
    password: str = Field(..., min_length=1, max_length=72)

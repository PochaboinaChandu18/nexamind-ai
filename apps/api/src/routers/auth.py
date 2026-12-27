"""
Authentication router for NexaMind AI API.
Handles user registration, login, token refresh, and user profile.
Implements secure stateful refresh token rotation and replay detection.

SECURITY: Refresh tokens are only returned via HttpOnly cookies.
Access tokens are returned in JSON response only.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..models.refresh_token import RefreshToken
from ..models.user import User
from ..schemas.auth import (
    LoginRequest,
    RegisterRequest,
    require_valid_origin,
)
from ..utils.jwt import (
    create_access_token,
    generate_opaque_refresh_token,
    hash_refresh_token,
    verify_token,
)
from ..utils.security import hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_PREFIX}/auth/login", auto_error=False)

# Cookie settings for refresh token
REFRESH_COOKIE_NAME = "refresh_token"
REFRESH_COOKIE_PATH = "/api/v1"


def validate_auth_origin(request: Request) -> str:
    """Dependency that validates Origin for auth endpoints."""
    return require_valid_origin(request, settings.CORS_ORIGINS)


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    """Set refresh token in HttpOnly cookie with security attributes."""
    max_age = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=max_age,
        expires=max_age,
        path=REFRESH_COOKIE_PATH,
        domain=None,  # Will be set for production
        secure=True,  # HTTPS only
        httponly=True,  # Not accessible via JavaScript
        samesite="none",  # Allow cross-site in production with Secure
    )


def _clear_refresh_cookie(response: Response) -> None:
    """Clear refresh token cookie."""
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    db: AsyncSession = Depends(get_db),
    *,
    _origin: str = Depends(validate_auth_origin),
    response: Response,
):
    """Register a new user account. Returns access token in JSON, sets refresh token in cookie."""
    # Check if user already exists
    result = await db.execute(select(User).where(User.email == body.email))
    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    # Hash password and create user
    password_hash = hash_password(body.password)
    user = User(email=body.email, password_hash=password_hash, name=body.name)
    db.add(user)

    try:
        await db.flush()  # Get user.id

        # Generate tokens
        access_token = create_access_token({"sub": str(user.id), "email": user.email})

        # Opaque refresh token
        raw_refresh_token = generate_opaque_refresh_token()
        token_hash = hash_refresh_token(raw_refresh_token)
        family_id = uuid.uuid4()
        expires_at = datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        refresh_token_record = RefreshToken(
            user_id=user.id, token_hash=token_hash, family_id=family_id, expires_at=expires_at
        )
        db.add(refresh_token_record)

        await db.commit()
        await db.refresh(user)
    except Exception:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Registration failed"
        ) from None

    # Set refresh token in HttpOnly cookie
    _set_refresh_cookie(response, raw_refresh_token)

    return {
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@router.post("/login")
async def login(
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
    *,
    _origin: str = Depends(validate_auth_origin),
    response: Response,
):
    """Authenticate user and return access token in JSON, sets refresh token in cookie."""
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Generate tokens
    access_token = create_access_token({"sub": str(user.id), "email": user.email})

    # Opaque refresh token
    raw_refresh_token = generate_opaque_refresh_token()
    token_hash = hash_refresh_token(raw_refresh_token)
    family_id = uuid.uuid4()
    expires_at = datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    refresh_token_record = RefreshToken(
        user_id=user.id, token_hash=token_hash, family_id=family_id, expires_at=expires_at
    )
    db.add(refresh_token_record)

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Login failed"
        ) from None

    # Set refresh token in HttpOnly cookie
    _set_refresh_cookie(response, raw_refresh_token)

    return {
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@router.post("/refresh")
async def refresh_token(
    fastapi_request: Request,
    db: AsyncSession = Depends(get_db),
    *,
    _origin: str = Depends(validate_auth_origin),
    response: Response,
):
    """
    Refresh access token using refresh token from HttpOnly cookie.
    Sets new refresh token in cookie (rotation enabled).

    SECURITY BEHAVIOR:
    - Refresh token obtained ONLY from HttpOnly cookie
    - Revoked refresh token reuse triggers full family revocation
    - Concurrent requests with same token: Second request's family revocation CAN
      revoke the replacement token created by the first request
    - This is strict replay protection; concurrent refresh calls may require re-auth

    Frontend should implement single-flight refresh coordination for better UX.
    """
    # Get refresh token from HttpOnly cookie - cookie-only architecture
    refresh_token = fastapi_request.cookies.get(REFRESH_COOKIE_NAME)

    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not found in cookie",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_hash = hash_refresh_token(refresh_token)

    # Atomic lookup with row lock
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
    )
    token_record = result.scalar_one_or_none()

    if not token_record:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Replay detection: If token is already revoked, revoke the entire family
    if token_record.revoked_at is not None:
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == token_record.family_id)
            .values(revoked_at=datetime.now(UTC))
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Security breach detected: invalid token state",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Check expiration
    if token_record.expires_at < datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Valid token: Perform rotation
    # 1. Revoke current token
    token_record.revoked_at = datetime.now(UTC)

    # 2. Get user info
    user_result = await db.execute(select(User).where(User.id == token_record.user_id))
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    # 3. Issue new tokens
    new_access_token = create_access_token({"sub": str(user.id), "email": user.email})
    new_raw_refresh_token = generate_opaque_refresh_token()
    new_token_hash = hash_refresh_token(new_raw_refresh_token)
    new_expires_at = datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    new_refresh_record = RefreshToken(
        user_id=user.id,
        token_hash=new_token_hash,
        family_id=token_record.family_id,  # Preserve family_id
        expires_at=new_expires_at,
    )
    db.add(new_refresh_record)

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Token refresh failed"
        ) from None

    # Set new refresh token in HttpOnly cookie
    _set_refresh_cookie(response, new_raw_refresh_token)

    return {
        "access_token": new_access_token,
        "token_type": "Bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@router.post("/logout")
async def logout(
    fastapi_request: Request,
    db: AsyncSession = Depends(get_db),
    *,
    _origin: str = Depends(validate_auth_origin),
    response: Response,
):
    """
    Revoke a refresh token (logout).
    Revokes the refresh token from HttpOnly cookie.
    """
    # Get refresh token from HttpOnly cookie only
    refresh_token = fastapi_request.cookies.get(REFRESH_COOKIE_NAME)
    if not refresh_token:
        return {"detail": "No refresh token to revoke"}

    token_hash = hash_refresh_token(refresh_token)

    # Atomic lookup with row lock
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
    )
    token_record = result.scalar_one_or_none()

    if token_record and token_record.revoked_at is None:
        token_record.revoked_at = datetime.now(UTC)
        try:
            await db.commit()
        except Exception:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Logout failed"
            ) from None

    return {"detail": "Successfully logged out"}


async def get_current_user(
    db: Annotated[AsyncSession, Depends(get_db)],
    token: Annotated[str, Depends(oauth2_scheme)],
) -> User:
    """Get the current authenticated user from the access token."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = verify_token(token, token_type="access")
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return user


async def get_current_user_optional(
    db: Annotated[AsyncSession, Depends(get_db)],
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
) -> User | None:
    """Get current user if token is valid, otherwise return None."""
    if not token:
        return None

    payload = verify_token(token, token_type="access")
    if not payload:
        return None

    user_id = payload.get("sub")
    if not user_id:
        return None

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    return user


@router.get("/me")
async def get_me(current_user: Annotated[User, Depends(get_current_user)]):
    """Get current user profile."""
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "name": current_user.name,
        "created_at": current_user.created_at,
        "updated_at": current_user.updated_at,
    }

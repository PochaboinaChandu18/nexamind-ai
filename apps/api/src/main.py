import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .database import get_db
from .routers import auth_router, chat_router, documents_router

logger = logging.getLogger(__name__)


def _rate_limit_handler(request: Request, exc: Exception) -> Response:
    """Handler for rate limit exceeded errors - matches Starlette's ExceptionHandler protocol."""
    if isinstance(exc, RateLimitExceeded):
        return _rate_limit_exceeded_handler(request, exc)
    raise exc


# Disable rate limiting in test environments (TEST_MODE env variable set by pytest)
TEST_MODE = os.environ.get("TEST_MODE") == "true"

if TEST_MODE:
    limiter = Limiter(key_func=get_remote_address, enabled=False)
else:
    limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    yield
    # Shutdown
    print(f"Shutting down {settings.APP_NAME}")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
    )

    # Rate limiting
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)

    # CORS with explicit origin and credentials for cookie-based auth
    # Credentials mode required for HttpOnly refresh token cookies
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routers
    app.include_router(auth_router, prefix=settings.API_PREFIX)
    app.include_router(chat_router, prefix=settings.API_PREFIX)
    app.include_router(documents_router, prefix=settings.API_PREFIX)

    # Health check
    @app.get("/health", tags=["health"])
    @limiter.limit("60/minute")
    async def health_check(
        request: Request, response: Response, db: AsyncSession = Depends(get_db)
    ):
        db_status = "healthy"
        try:
            await db.execute(text("SELECT 1"))
        except Exception:
            logger.exception("Database health check failed")
            db_status = "unhealthy"

        overall = "healthy" if db_status == "healthy" else "unhealthy"
        if db_status == "unhealthy":
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": overall, "version": settings.APP_VERSION, "database": db_status}

    # API router placeholder
    @app.get(settings.API_PREFIX, tags=["root"])
    @limiter.limit("60/minute")
    async def api_root(request: Request):
        return {"message": "NexaMind AI API", "version": settings.APP_VERSION}

    return app


app = create_app()

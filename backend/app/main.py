"""FastAPI application entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.gzip import GZipMiddleware

from .api.chat_router import router as chat_router
from .api.keys_router import router as keys_router
from .api.router import router as api_router
from .api.search_router import router as search_router
from .auth.router import router as auth_router
from .config import settings
from .database import init_db
from .logging_config import configure_logging, get_logger

configure_logging()
log = get_logger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    await init_db()
    log.info("app.startup", env=settings.environment)
    yield
    log.info("app.shutdown")


app = FastAPI(
    title="TranscribeIt API",
    version="0.1.0",
    description="Self-hosted video/audio transcription + RAG chat service.",
    lifespan=lifespan,
    docs_url="/docs" if not settings.is_production else None,
    redoc_url=None,
    openapi_url="/openapi.json" if not settings.is_production else None,
)

# ---- Middleware ---------------------------------------------------------

app.add_middleware(GZipMiddleware, minimum_size=1024)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    max_age=600,
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    if settings.is_production:
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    return response


# ---- Error handling -----------------------------------------------------


@app.exception_handler(RequestValidationError)
async def _validation_exc(request: Request, exc: RequestValidationError):  # noqa: ARG001
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "validation_error", "errors": exc.errors()},
    )


@app.exception_handler(Exception)
async def _unhandled_exc(request: Request, exc: Exception):
    log.exception("unhandled", path=str(request.url.path), error=str(exc))
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "internal_server_error"},
    )


# ---- Routes -------------------------------------------------------------

app.include_router(auth_router, prefix="/api/v1")
app.include_router(api_router)
app.include_router(keys_router)
app.include_router(search_router)
app.include_router(chat_router)


@app.get("/health", tags=["meta"])
async def health() -> dict:
    return {"status": "ok", "version": app.version}

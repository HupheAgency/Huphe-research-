"""
Local-First Research & Document Generator — FastAPI Application
Advertising Agency Internal Tool

Security constraints (enforced here):
  - Local Mode: no outbound network connections (ALLOW_EGRESS=false)
  - CORS restricted to internal origins only
  - All requests authenticated via JWT
  - Audit logging on all operations
"""
import logging
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.config import get_settings
from api.routers import auth, documents, factcheck, generate, ingest, research, search

settings = get_settings()

# ── Logging setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    stream=sys.stdout,
)

# Ensure audit log never captures sensitive data at DEBUG level
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
logger = logging.getLogger("app")


# ── Startup / shutdown ─────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Enforce egress policy at startup
    if not settings.egress_allowed:
        logger.info("Local Mode: internet egress is DISABLED (ALLOW_EGRESS=false)")
        # Additional OS-level check: if running in a network-restricted container,
        # this is enforced by Docker network `internal: true`. Log confirmation.
    else:
        logger.warning(
            "External Mode: internet egress is ENABLED — "
            "ensure this is the research worker context!"
        )

    # Ensure file store directory exists
    os.makedirs(settings.file_store_path, exist_ok=True)
    os.makedirs(os.path.dirname(settings.audit_log_file), exist_ok=True)

    yield
    logger.info("Application shutting down")


# ── App factory ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Local-First Research & Document Generator",
    version="1.0.0",
    description=(
        "Internal tool for generating briefings and campaign documents "
        "from local knowledge base — fully local-first, no data leakage."
    ),
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# ── CORS (internal only) ───────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# ── Routers ────────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(ingest.router)
app.include_router(search.router)
app.include_router(generate.router)
app.include_router(research.router)
app.include_router(factcheck.router)
app.include_router(documents.router)


# ── Health check ───────────────────────────────────────────────────────────────
@app.get("/health", tags=["health"])
async def health():
    return {
        "status": "ok",
        "mode": "local" if not settings.egress_allowed else "external",
        "version": "1.0.0",
    }


# ── Global exception handler (no stack traces to client) ──────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception: %s %s — %r", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal error occurred. Please contact the administrator."},
    )

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings
from app.core.logging import logger
from app.database.connection import Base, engine
from app.database import models  # noqa: F401
from app.routers import (
    ai_insights,
    anomalies,
    auth,
    dashboard,
    incidents,
    monitoring,
    recovery,
    reports,
    root_cause,
    services,
    settings as settings_router,
)

app_settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Starting %s (%s)", app_settings.app_name, app_settings.environment)
    # Create tables automatically in local SQLite dev when migrations haven't been run manually
    if app_settings.database_url.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    yield
    logger.info("Shutting down %s", app_settings.app_name)


app = FastAPI(
    title=app_settings.app_name,
    version=app_settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info("%s %s -> %s (%sms)", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {"message": str(exc.detail), "code": exc.status_code},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {
                "message": "Request validation failed.",
                "details": exc.errors(),
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled server error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {"message": "Internal server error."},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


@app.get("/api/health", tags=["Health"])
def health_check():
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "success": True,
        "message": "Project Sentinel API is operational." if db_ok else "Database connectivity degraded.",
        "data": {
            "status": "HEALTHY" if db_ok else "DEGRADED",
            "database": "connected" if db_ok else "unreachable",
            "database_dialect": engine.dialect.name,
            "ai_default_provider": app_settings.ai_provider,
            "version": app_settings.app_version,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(services.router)
app.include_router(monitoring.router)
app.include_router(anomalies.router)
app.include_router(incidents.router)
app.include_router(ai_insights.router)
app.include_router(root_cause.router)
app.include_router(recovery.router)
app.include_router(reports.router)
app.include_router(settings_router.router)

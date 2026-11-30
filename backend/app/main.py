from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.core.rate_limit import check_rate_limit, ping_redis
from app.db.session import init_db

logging.basicConfig(
    level=logging.INFO if not settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s :: %(message)s",
)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.enforce_production_requirements()
    # In production, Alembic owns schema migrations (see docker-entrypoint.sh).
    if not settings.is_production:
        init_db()
    try:
        from app.db.session import session_scope
        from app.services.integrations_bootstrap import seed_integration_status

        with session_scope() as db:
            seed_integration_status(db)
    except Exception:
        logger.exception("integration bootstrap failed")
    logger.info(
        "AI Career Agent ready | env=%s ai=%s db=%s",
        settings.environment,
        "llm" if settings.llm_configured else "heuristic",
        "postgres" if settings.is_postgres else "sqlite",
    )
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Autonomous startup discovery, candidate intelligence, job matching and founder outreach. "
        "All external data is treated as untrusted. LinkedIn is read only with the user's own "
        "signed-in session, their data export, or text they paste."
    ),
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/api/docs",
    redoc_url=None if settings.is_production else "/api/redoc",
    openapi_url=None if settings.is_production else "/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With"],
    expose_headers=["X-Request-ID"],
    max_age=600,
)


@app.middleware("http")
async def observability_and_limits(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    started = time.perf_counter()
    path = request.url.path
    if path.startswith("/api") and request.method != "OPTIONS" and not path.endswith(("/health", "/docs", "/openapi.json")):
        try:
            check_rate_limit(request, "api", settings.rate_limit_api_per_minute, 60)
        except Exception as exc:
            from fastapi import HTTPException

            if isinstance(exc, HTTPException):
                return JSONResponse(
                    status_code=exc.status_code,
                    content={"detail": exc.detail, "request_id": request_id},
                    headers={"Retry-After": "30", "X-Request-ID": request_id},
                )
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("unhandled error on %s %s", request.method, path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": request_id},
            headers={"X-Request-ID": request_id},
        )
    duration_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time-ms"] = f"{duration_ms:.1f}"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if duration_ms > 3000:
        logger.warning("slow request %s %s %.0fms", request.method, path, duration_ms)
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err.get("loc", []) if p != "body")
        errors.append({"field": loc or "body", "message": err.get("msg", "invalid value")})
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Validation failed", "errors": errors},
    )


@app.get("/", include_in_schema=False)
def root():
    payload = {
        "name": settings.app_name,
        "version": "1.0.0",
        "health": "/api/health",
    }
    if not settings.is_production:
        payload["docs"] = "/api/docs"
    return payload


@app.get("/api/health", tags=["system"])
def health():
    from sqlalchemy import text

    from app.db.session import engine

    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    redis_ok = ping_redis() if settings.is_production else True
    healthy = db_ok and redis_ok
    payload = {
        "status": "ok" if healthy else "degraded",
        "database": "ok" if db_ok else "unavailable",
        "database_kind": "postgresql" if settings.is_postgres else "sqlite",
        "ai_mode": "llm" if settings.llm_configured else "heuristic",
        "live_discovery": settings.enable_live_discovery,
        "environment": settings.environment,
    }
    if settings.is_production:
        payload["redis"] = "ok" if redis_ok else "unavailable"
    return payload


app.include_router(api_router, prefix=settings.api_prefix)

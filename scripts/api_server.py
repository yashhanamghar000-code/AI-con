#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Admiro API Server.

FastAPI application assembly: configuration, middleware (request IDs, security
headers, CORS, body limits, rate limiting, API versioning), error envelopes,
observability (structured logs, Prometheus metrics, optional Sentry), health/
readiness probes, domain routers and the admiro-web SPA.

Run locally:   python scripts/api_server.py
Production:    gunicorn -c gunicorn.conf.py scripts.api_server:app
"""

import logging
import os
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
AGENTS_DIR = SCRIPTS_DIR / "agents"
FRONTEND_DIR = PROJECT_ROOT / "admiro-web" / "dist"
DB_PATH = PROJECT_ROOT / "admiro_app.db"

for p in (str(PROJECT_ROOT), str(SCRIPTS_DIR), str(AGENTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from fastapi import Depends, FastAPI, HTTPException, Header, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from admiro_backend.config.settings import settings
from admiro_backend.core.logging_config import configure_logging

configure_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)
logger = logging.getLogger("admiro.api")

from admiro_backend.container import container
from admiro_backend.core import metrics
from admiro_backend.core.errors import install_error_handlers
from admiro_backend.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    EntityNotFoundError,
    ValidationError,
)
from admiro_backend.core.middleware import (
    ApiVersionMiddleware,
    BodySizeLimitMiddleware,
    RateLimitMiddleware,
    AppControlMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from admiro_backend.core.security import GUEST_ID
from admiro_backend.api.schemas.auth_schemas import RegisterRequest, LoginRequest
from admiro_backend.api.schemas.onboarding_schemas import OnboardingSaveRequest
from admiro_backend.api.schemas.stream_schemas import StreamRecommendRequest
from admiro_backend.api.schemas.chat_schemas import ChatRequest
from admiro_backend.api.routes import (
    admin_router,
    auth_router,
    chat_router,
    college_router,
    journey_router,
    onboarding_router,
    stream_router,
    subscription_router,
    career_router,
    admission_router,
    growth_router,
    admin_panel_router,
    config_router,
)
from admiro_backend.api.dependencies import require_subscription

# Backward-compatible re-exports
from auth import (  # noqa: E402,F401
    create_access_token,
    decode_access_token,
    extract_token_from_header,
    hash_password,
    verify_password,
    JWT_SECRET,
    JWT_ALGORITHM,
)
from db import db_manager  # noqa: E402,F401
from cache_service import get_cache_service  # noqa: E402


# ---------------------------------------------------------------------------
# Optional error tracking
# ---------------------------------------------------------------------------
def _init_sentry() -> None:
    if not settings.SENTRY_DSN:
        return
    try:
        import sentry_sdk
        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            environment=settings.ENVIRONMENT,
            release=f"admiro-api@{settings.APP_VERSION}",
            traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
            send_default_pii=False,
        )
        logger.info("Sentry error tracking enabled.")
    except ImportError:
        logger.warning("SENTRY_DSN is set but sentry-sdk is not installed (pip install sentry-sdk).")


_init_sentry()


# ---------------------------------------------------------------------------
# Lifespan (startup / graceful shutdown)
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Admiro API starting", extra={"environment": settings.ENVIRONMENT, "version": settings.APP_VERSION,
                                            "database": "postgresql" if container.db_manager.is_postgres else "sqlite",
                                            "cache": get_cache_service().backend})
    if not settings.is_production:
        logger.warning("Running with ENVIRONMENT=%s: demo tokens, API docs, LAN CORS and password-reset tokens "
                       "in API responses are ENABLED. Never expose this instance publicly.", settings.ENVIRONMENT)
    if settings.is_production and get_cache_service().backend != "redis":
        logger.warning("Production is running WITHOUT Redis: rate limits, token revocation and PDF "
                       "reports are per-process. Set REDIS_URL.")
    try:
        if container.admin_auth.ensure_super_admin() is None:
            logger.warning("Admin panel login is OFF: set ADMIN_EMAIL and ADMIN_PASSWORD_HASH (or ADMIN_PASSWORD).")
    except Exception as e:  # pragma: no cover - never block start-up on this
        logger.error("Could not apply the admin login from the environment: %s", e)
    if settings.WARM_ON_STARTUP:
        # Background thread: the server accepts requests (and health checks) immediately while the
        # pipeline, ML model and data load; the first student no longer waits ~10 s for a cold start.
        import threading

        def _warm():
            try:
                container.chat_service.warm_up()
                if settings.WHISPER_PRELOAD:
                    from admiro_backend.services.chat import speech_service
                    speech_service.preload()
            except Exception as e:  # pragma: no cover - warm-up is best-effort
                logger.warning("Startup warm-up failed: %s", e)

        threading.Thread(target=_warm, name="warmup", daemon=True).start()
    alerts_stop = None
    if settings.ALERTS_ENABLED:
        # CAP deadline reminders (in-app + push). Deduplicated per event/date, so several
        # workers or restarts never send the same reminder twice.
        import threading
        alerts_stop = threading.Event()

        def _alerts():
            delay = 30  # first run shortly after start-up, then every ALERTS_INTERVAL_HOURS
            while not alerts_stop.wait(delay):
                delay = max(1.0, settings.ALERTS_INTERVAL_HOURS) * 3600
                try:
                    n = container.journey_service_factory().send_deadline_reminders()
                    if n:
                        logger.info("Sent %s CAP deadline reminders", n)
                except Exception as e:  # pragma: no cover - best-effort
                    logger.warning("Deadline reminders failed: %s", e)

        threading.Thread(target=_alerts, name="cap-alerts", daemon=True).start()
    yield
    if alerts_stop is not None:
        alerts_stop.set()
    logger.info("Admiro API shutting down: draining in-flight chat jobs.")
    try:
        from admiro_backend.services.chat.chat_service import _CHAT_EXECUTOR
        _CHAT_EXECUTOR.shutdown(wait=True, cancel_futures=True)
    except Exception as e:  # pragma: no cover
        logger.warning("Executor shutdown error: %s", e)


app = FastAPI(
    title="Admiro College & Career Foundation API",
    description="Evidence-grounded education counselling and student onboarding platform.",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.DOCS_ENABLED else None,
    redoc_url="/redoc" if settings.DOCS_ENABLED else None,
    openapi_url="/openapi.json" if settings.DOCS_ENABLED else None,
)


# ---------------------------------------------------------------------------
# Middleware (added innermost -> outermost)
# ---------------------------------------------------------------------------
def _uid_from_token(raw: str) -> Optional[str]:
    try:
        return container.token_provider.decode_token(raw).get("sub")
    except Exception:
        return None


def _role_from_token(raw: str) -> Optional[str]:
    """Role used to let staff through maintenance mode. Only a real admin-panel session counts as admin."""
    from admiro_backend.core.security import effective_user_role
    try:
        return effective_user_role(container.token_provider.decode_token(raw).get("role"))
    except Exception:
        pass
    try:
        container.admin_auth.session(raw)
        return "admin"
    except Exception:
        return None


app.add_middleware(AppControlMiddleware, config_getter=lambda: container.app_config, role_decoder=_role_from_token)
app.add_middleware(RateLimitMiddleware, cache_getter=get_cache_service, token_decoder=_uid_from_token)
app.add_middleware(
    BodySizeLimitMiddleware,
    max_bytes=settings.MAX_REQUEST_BYTES,
    # Only the multipart upload routes get a larger budget (+64 KB for multipart framing).
    path_limits={
        "/api/chat/upload-pdf": settings.PDF_UPLOAD_MAX_BYTES + 65_536,
        "/api/documents/check": settings.PDF_UPLOAD_MAX_BYTES + 65_536,
        "/api/chat/transcribe": settings.AUDIO_UPLOAD_MAX_BYTES + 65_536,
    },
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Admiro-Client", "X-Admiro-App-Version",
                   "Accept-Language"],
    expose_headers=["X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining", "Retry-After"],
    max_age=600,
)
if settings.TRUSTED_HOSTS and settings.TRUSTED_HOSTS != ["*"]:
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.TRUSTED_HOSTS)
app.add_middleware(SecurityHeadersMiddleware, hsts=settings.ENABLE_HSTS)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(ApiVersionMiddleware)

install_error_handlers(app)

app.include_router(auth_router)
app.include_router(onboarding_router)
app.include_router(stream_router)
app.include_router(chat_router)
app.include_router(college_router)
app.include_router(admin_router)
app.include_router(journey_router)
app.include_router(subscription_router)
app.include_router(career_router)
app.include_router(admission_router)
app.include_router(growth_router)
app.include_router(admin_panel_router)
app.include_router(config_router)


# ---------------------------------------------------------------------------
# CAP Option Form Blunder Detector & Risk Auditor Endpoint
# ---------------------------------------------------------------------------
class AuditOptionItem(BaseModel):
    preference_no: int
    institute_code: str = Field(..., max_length=20)
    institute_name: Optional[str] = Field(None, max_length=300)
    branch: Optional[str] = Field("Computer Engineering", max_length=200)
    cutoff_percentile: Optional[float] = None
    choice_code: Optional[str] = Field(None, max_length=32)


class AuditOptionFormRequest(BaseModel):
    student_profile: Dict[str, Any]
    options: List[AuditOptionItem] = Field(..., max_length=300)


@app.post("/api/audit-option-form", tags=["CAP Tools"], dependencies=[Depends(require_subscription)])
def audit_option_form_endpoint(payload: AuditOptionFormRequest) -> Dict[str, Any]:
    """Audits a drafted CAP Option Form for auto-freeze risks, inversions, and safety gaps."""
    try:
        from cap_blunder_auditor import CAPOptionFormAuditor
    except ImportError:
        from scripts.cap_blunder_auditor import CAPOptionFormAuditor

    auditor = CAPOptionFormAuditor(cutoff_agent=None)
    options_dicts = [opt.model_dump() for opt in payload.options]
    report = auditor.audit_option_form(options_dicts, payload.student_profile)
    return {"success": True, "data": report.to_dict()}


# ---------------------------------------------------------------------------
# Health, readiness & metrics
# ---------------------------------------------------------------------------
@app.get("/api/health", tags=["Ops"])
def health():
    """Liveness probe: process is up. Cheap; never touches external dependencies."""
    db_status = "postgresql" if container.db_manager.is_postgres else "sqlite"
    return {
        "status": "healthy",
        "service": "Admiro",
        "brand": "Admiro",
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "agents_loaded": bool(container.chat_service._orchestrator is not None),
        "cutoffs_indexed_institutes": len(getattr(container.cutoff_service.agent, "colleges_data", {})) if container.cutoff_service._cutoff_agent else 0,
        "vector_profiles_indexed": 0,
        "database": db_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/ready", tags=["Ops"])
def readiness():
    """Readiness probe: dependencies reachable. Returns 503 so load balancers drain the instance."""
    cache = get_cache_service()
    checks = {
        "database": container.db_manager.ping(),
        "cache": cache.ping(),
    }
    ready = all(checks.values())
    body = {"status": "ready" if ready else "degraded", "checks": checks, "cache_backend": cache.backend}
    return JSONResponse(status_code=200 if ready else 503, content=body)


@app.get("/metrics", include_in_schema=False)
def prometheus_metrics(authorization: Optional[str] = Header(None)):
    if not settings.METRICS_ENABLED:
        raise HTTPException(status_code=404, detail="Not found")
    if settings.METRICS_TOKEN and authorization != f"Bearer {settings.METRICS_TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")
    metrics.set_gauge("admiro_cache_hit_ratio", get_cache_service().get_stats()["hit_ratio"])
    return PlainTextResponse(metrics.render(), media_type="text/plain; version=0.0.4")


# ---------------------------------------------------------------------------
# BACKWARD COMPATIBLE HANDLERS (direct function calls in tests)
# These enforce exactly the same tenant rules as the HTTP routes.
# ---------------------------------------------------------------------------
def _claims_or_none(authorization: Optional[Any], token: Optional[Any]) -> Optional[Dict[str, Any]]:
    raw = container.token_provider.extract_token_from_header(
        authorization if isinstance(authorization, str) else None,
        token if isinstance(token, str) else None,
    )
    if not raw:
        return None
    try:
        return container.token_provider.decode_token(raw)
    except AuthenticationError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


def register(req: RegisterRequest) -> Dict[str, Any]:
    try:
        user, tokens = container.auth_service.register_with_tokens(name=req.name, email=req.email,
                                                                   password=req.password, consent=req.consent)
        return {"success": True, "message": "Account created successfully.", "token": tokens["access_token"],
                "refresh_token": tokens["refresh_token"], "user": user}
    except (ConflictError, ValidationError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


def login(req: LoginRequest) -> Dict[str, Any]:
    try:
        user, tokens = container.auth_service.login_with_tokens(email=req.email, password=req.password)
        return {"success": True, "message": "Login successful.", "token": tokens["access_token"],
                "refresh_token": tokens["refresh_token"], "user": user}
    except AuthenticationError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


def get_current_user(authorization: Optional[Any] = Header(None), token: Optional[Any] = Query(None)) -> Dict[str, Any]:
    claims = _claims_or_none(authorization, token)
    if not claims:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authorization token.")
    try:
        return container.auth_service.describe(claims)
    except EntityNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


def save_onboarding(req: OnboardingSaveRequest, authorization: Optional[Any] = Header(None),
                    token: Optional[Any] = Query(None)) -> Dict[str, Any]:
    claims = _claims_or_none(authorization, token if isinstance(token, str) else getattr(req, "token", None))
    if not claims:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required. Please log in.")
    payload = req.model_dump(exclude={"token"})
    return container.onboarding_service.save_profile(user_id=claims["sub"], payload=payload,
                                                     authenticated_user_id=claims["sub"])


def get_profile(user_id: str, authorization: Optional[Any] = Header(None), token: Optional[Any] = Query(None)) -> Dict[str, Any]:
    claims = _claims_or_none(authorization, token)
    if not claims:
        if user_id == GUEST_ID:
            return container.onboarding_service.empty_profile(GUEST_ID)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required. Please log in.")
    try:
        return container.onboarding_service.get_profile(user_id=user_id, authenticated_user_id=claims["sub"])
    except AuthorizationError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


def calculate_stream_recommendation(req: StreamRecommendRequest) -> Dict[str, Any]:
    return container.onboarding_service.calculate_stream(
        marks=req.marks, interests=req.interests or {}, aptitude_scores=req.aptitude_scores or {}
    )


def chat(req: ChatRequest, authorization: Optional[Any] = Header(None), token: Optional[Any] = Query(None)) -> Dict[str, Any]:
    if not req.query or not req.query.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty query provided.")
    claims = _claims_or_none(authorization, token if isinstance(token, str) else getattr(req, "token", None))
    return container.chat_service.answer_query(
        query=req.query, user_id=claims["sub"] if claims else GUEST_ID,
        session_id=req.session_id, claims=claims,
    )


def get_chat_history(user_id: str, authorization: Optional[Any] = Header(None), token: Optional[Any] = Query(None),
                     limit: int = 50) -> Dict[str, Any]:
    claims = _claims_or_none(authorization, token)
    if not claims:
        if user_id == GUEST_ID:
            return {"success": True, "user_id": GUEST_ID, "total_messages": 0, "history": []}
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required. Please log in.")
    try:
        return container.chat_service.get_user_history(user_id=user_id, authenticated_uid=claims["sub"], limit=limit)
    except AuthorizationError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


def search_colleges(
    branch: Optional[str] = None,
    category: Optional[str] = None,
    min_percentile: Optional[float] = None,
    max_percentile: Optional[float] = None,
    location: Optional[str] = None,
    percentile: Optional[float] = None,
    query: Optional[str] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    limit = max(1, min(int(limit), 100))
    if min_percentile is not None or max_percentile is not None or branch or location or percentile is not None:
        results = container.cutoff_service.search_cutoffs(
            branch=branch, category=category or "GOPENS", min_percentile=min_percentile,
            max_percentile=max_percentile, location=location, percentile=percentile, limit=limit,
        )
        return {"success": True, "mode": "cutoffs", "total": len(results), "results": results}

    if query:
        matches = container.resolver_service.search_directory(query=query, limit=limit)
        return {"success": True, "mode": "directory", "total": len(matches), "results": matches}

    return {"success": True, "mode": "empty", "total": 0, "results": []}


class AgentManagerFacade:
    """Agent Manager facade for backward compatibility."""

    def __init__(self, chat_svc):
        self._chat_svc = chat_svc

    @property
    def orchestrator(self):
        return self._chat_svc.orchestrator

    @property
    def cutoff_agent(self):
        return container.cutoff_service.agent

    @property
    def is_loaded(self):
        return self._chat_svc._orchestrator is not None

    def load_agents(self):
        _ = self.orchestrator


agent_manager = AgentManagerFacade(container.chat_service)


# ---------------------------------------------------------------------------
# admiro-web SPA (in production, prefer serving dist/ from a CDN — see deploy/)
# ---------------------------------------------------------------------------
class ImmutableStaticFiles(StaticFiles):
    """Vite emits content-hashed filenames under /assets, so they can be cached forever."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


if FRONTEND_DIR.is_dir():
    assets_dir = FRONTEND_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", ImmutableStaticFiles(directory=str(assets_dir)), name="admiro_assets")

    @app.get("/favicon.svg", include_in_schema=False)
    def serve_favicon():
        target = FRONTEND_DIR / "favicon.svg"
        if target.is_file():
            return FileResponse(str(target), media_type="image/svg+xml",
                                headers={"Cache-Control": "public, max-age=86400"})
        raise HTTPException(status_code=404, detail="favicon.svg not found")


def _public_or_dist_file(filename: str) -> Optional[Path]:
    for base in (FRONTEND_DIR, PROJECT_ROOT / "admiro-web" / "public"):
        candidate = base / filename
        if candidate.is_file():
            return candidate
    return None


@app.get("/robots.txt", include_in_schema=False)
def serve_robots():
    target = _public_or_dist_file("robots.txt")
    if target is not None:
        return FileResponse(str(target), media_type="text/plain", headers={"Cache-Control": "public, max-age=3600"})
    raise HTTPException(status_code=404, detail="robots.txt not found")


@app.get("/sitemap.xml", include_in_schema=False)
def serve_sitemap():
    target = _public_or_dist_file("sitemap.xml")
    if target is not None:
        return FileResponse(str(target), media_type="application/xml", headers={"Cache-Control": "public, max-age=3600"})
    raise HTTPException(status_code=404, detail="sitemap.xml not found")


@app.get("/llms.txt", include_in_schema=False)
def serve_llms_txt():
    target = _public_or_dist_file("llms.txt")
    if target is not None:
        return FileResponse(str(target), media_type="text/plain; charset=utf-8", headers={"Cache-Control": "public, max-age=3600"})
    raise HTTPException(status_code=404, detail="llms.txt not found")


def _spa_index(noindex: bool = False):
    index_file = FRONTEND_DIR / "index.html"
    if index_file.is_file():
        headers = {"Cache-Control": "no-cache"}
        if noindex:
            headers["X-Robots-Tag"] = "noindex, nofollow"
        return FileResponse(str(index_file), headers=headers)
    return None


@app.get("/", include_in_schema=False)
def serve_index():
    resp = _spa_index(noindex=False)
    if resp is not None:
        return resp
    return {"service": "Admiro College Consultant", "status": "online",
            "documentation": "/docs" if settings.DOCS_ENABLED else None}


_NOINDEX_PREFIXES = ("app", "onboarding", "login", "signup", "admin", "subscribe")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa_fallback(full_path: str):
    """Serve the SPA index for client-side routes (never for /api/*)."""
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")
    first_seg = full_path.lstrip("/").split("/", 1)[0].lower()
    is_noindex = first_seg in _NOINDEX_PREFIXES
    resp = _spa_index(noindex=is_noindex)
    if resp is not None:
        return resp
    raise HTTPException(status_code=404, detail="Frontend build not found")


if __name__ == "__main__":
    import argparse
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default=os.environ.get("HOST", "0.0.0.0"))  # LAN access for Expo dev
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    args, _ = parser.parse_known_args()
    uvicorn.run(
        "api_server:app",
        host=args.host,
        port=args.port,
        timeout_keep_alive=120,
        timeout_graceful_shutdown=30,
        proxy_headers=settings.TRUST_PROXY_HEADERS,
        log_config=None,
        reload=False,
    )

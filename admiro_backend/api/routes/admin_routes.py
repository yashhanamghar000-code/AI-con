# -*- coding: utf-8 -*-
"""Operator endpoints. Every route needs an admin-panel session (the ADMIN_EMAIL login at /admin); student accounts
are never admins."""

from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from admiro_backend.api.dependencies import Principal, require_roles
from admiro_backend.container import container
from admiro_backend.core.exceptions import EntityNotFoundError

router = APIRouter(prefix="/api/admin", tags=["Admin"])
admin_only = require_roles("admin")


def _cache():
    try:
        from scripts.cache_service import get_cache_service
    except ImportError:  # pragma: no cover
        from cache_service import get_cache_service
    return get_cache_service()


class CacheInvalidateRequest(BaseModel):
    prefix: Optional[str] = Field(None, max_length=128, description="Key prefix, e.g. 'v2.3:cutoff:'. Omit to clear all.")


class GrantSubscriptionRequest(BaseModel):
    plan_id: str = Field("cap_season", max_length=48)
    days: Optional[int] = Field(None, ge=1, le=730, description="Override the plan duration (support / test accounts).")


class RoleUpdateRequest(BaseModel):
    role: Literal["student", "parent", "counselor"]


@router.get("/performance")
def admin_performance(principal: Principal = Depends(admin_only)):
    """p50 / p95 latency per API route over the recent window, slow-request counts and recent slow requests.

    A request slower than SLOW_REQUEST_SECONDS is also logged as WARNING ``slow_request`` (alert on it).
    """
    from admiro_backend.config.settings import settings
    from admiro_backend.core import metrics
    return {"success": True, "slow_threshold_ms": round(settings.SLOW_REQUEST_SECONDS * 1000),
            **metrics.latency_summary()}


@router.get("/stats")
def admin_stats(principal: Principal = Depends(admin_only)):
    db = container.db_manager
    return {
        "success": True,
        "users": db.count_users(),
        "database": "postgresql" if db.is_postgres else "sqlite",
        "schema_version": db.schema_version(),
        "cache": _cache().get_stats(),
        "orchestrator_loaded": container.chat_service._orchestrator is not None,
    }


@router.post("/cache/invalidate")
def admin_invalidate_cache(req: CacheInvalidateRequest, principal: Principal = Depends(admin_only)):
    cache = _cache()
    if req.prefix:
        removed = cache.invalidate_prefix(req.prefix)
    else:
        cache.invalidate_all()
        removed = None
    container.db_manager.record_audit_event("admin_cache_invalidate", principal.user_id, detail=req.prefix or "*")
    return {"success": True, "removed": removed}


@router.post("/users/{user_id}/role")
def admin_set_role(user_id: str, req: RoleUpdateRequest, principal: Principal = Depends(admin_only)):
    db = container.db_manager
    if not db.set_user_role(user_id, req.role):
        raise EntityNotFoundError("User not found.")
    db.bump_token_version(user_id)  # force re-login so the new role takes effect
    db.record_audit_event("admin_role_change", principal.user_id, detail=f"{user_id}->{req.role}")
    return {"success": True, "user_id": user_id, "role": req.role}


@router.post("/users/{user_id}/subscription")
def admin_grant_subscription(user_id: str, req: GrantSubscriptionRequest, principal: Principal = Depends(admin_only)):
    """Grant a plan without payment (support, scholarships, QA accounts). Audited."""
    status = container.subscription_service.grant(user_id, req.plan_id, days=req.days, granted_by=principal.user_id)
    return {"success": True, "user_id": user_id, **status}


@router.delete("/users/{user_id}/subscription")
def admin_cancel_subscription(user_id: str, principal: Principal = Depends(admin_only)):
    cancelled = container.subscription_service.cancel(user_id, by=principal.user_id)
    return {"success": True, "user_id": user_id, "cancelled": cancelled}

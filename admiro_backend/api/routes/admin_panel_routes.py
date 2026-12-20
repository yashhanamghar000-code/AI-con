# -*- coding: utf-8 -*-
"""
Super admin panel API (``/api/admin/panel``). Used by the web panel at ``/admin``.

Admin sessions are separate from app users (``typ=admin`` tokens from ``/auth/login``). Each route needs a
permission; the super admin has all of them, team members get the set of their role (see ``ROLE_PERMISSIONS``).
Every change is written to the audit log. Until a required two-step login is set up, only the account routes work.
"""

from typing import Callable, Dict, Literal, Optional

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel, Field

from admiro_backend.api.dependencies import get_client_ip
from admiro_backend.container import container
from admiro_backend.core.exceptions import AuthorizationError, EntityNotFoundError, ValidationError
from admiro_backend.services.admin.admin_auth import ROLE_PERMISSIONS, public_admin
from admiro_backend.services.admin.app_config import FEATURES

router = APIRouter(prefix="/api/admin/panel", tags=["Admin panel"])


class AdminContext:
    def __init__(self, admin: Dict, claims: Dict, ip: str):
        self.admin, self.claims, self.ip = admin, claims, ip

    @property
    def id(self) -> str:
        return self.admin["id"]


def require_admin(permission: Optional[str] = None, allow_setup: bool = False) -> Callable[..., AdminContext]:
    def _guard(request: Request, authorization: Optional[str] = Header(None)) -> AdminContext:
        raw = container.token_provider.extract_token_from_header(authorization, None)
        admin, claims = container.admin_auth.session(raw)
        if claims.get("setup_2fa") and not admin.get("totp_enabled") and not allow_setup:
            raise AuthorizationError("Set up two-step login first (Account page).")
        if permission and permission not in ROLE_PERMISSIONS.get(admin["role"], ()):
            raise AuthorizationError("Your admin role cannot do this.")
        return AdminContext(admin, claims, get_client_ip(request))
    return _guard


# ------------------------------------------------------------------ account
class LoginBody(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=200)


class SecondStepBody(BaseModel):
    mfa_token: str = Field(..., max_length=2000)
    code: str = Field(..., min_length=6, max_length=8)


class PasswordBody(BaseModel):
    current_password: str = Field(..., max_length=200)
    new_password: str = Field(..., max_length=200)


class CodeBody(BaseModel):
    code: str = Field(..., min_length=6, max_length=8)


class DisableTwoFactorBody(BaseModel):
    password: str = Field(..., max_length=200)
    code: str = Field(..., min_length=6, max_length=8)


@router.post("/auth/login")
def admin_login(body: LoginBody, request: Request):
    return {"success": True, **container.admin_auth.login(body.username, body.password, ip=get_client_ip(request))}


@router.post("/auth/2fa")
def admin_login_second_step(body: SecondStepBody, request: Request):
    return {"success": True, **container.admin_auth.login_second_step(body.mfa_token, body.code,
                                                                       ip=get_client_ip(request))}


@router.post("/auth/logout")
def admin_logout(ctx: AdminContext = Depends(require_admin(allow_setup=True))):
    container.admin_auth.logout(ctx.claims)
    return {"success": True}


@router.get("/me")
def admin_me(ctx: AdminContext = Depends(require_admin(allow_setup=True))):
    from admiro_backend.config.settings import settings
    return {"success": True, "admin": public_admin(ctx.admin),
            "two_factor_setup_required": bool(settings.ADMIN_REQUIRE_2FA and not ctx.admin.get("totp_enabled"))}


@router.post("/me/password")
def admin_change_password(body: PasswordBody, ctx: AdminContext = Depends(require_admin(allow_setup=True))):
    return {"success": True, **container.admin_auth.change_password(ctx.admin, body.current_password,
                                                                     body.new_password, ip=ctx.ip)}


@router.post("/me/2fa/setup")
def admin_2fa_setup(ctx: AdminContext = Depends(require_admin(allow_setup=True))):
    return {"success": True, **container.admin_auth.start_2fa_setup(ctx.admin)}


@router.post("/me/2fa/enable")
def admin_2fa_enable(body: CodeBody, ctx: AdminContext = Depends(require_admin(allow_setup=True))):
    return {"success": True, **container.admin_auth.enable_2fa(ctx.admin, body.code, ip=ctx.ip)}


@router.post("/me/2fa/disable")
def admin_2fa_disable(body: DisableTwoFactorBody, ctx: AdminContext = Depends(require_admin())):
    from admiro_backend.config.settings import settings
    if settings.ADMIN_REQUIRE_2FA:
        raise ValidationError("Two-step login is required on this server. Set it up again on a new phone instead "
                              "(ask the super admin to reset it).")
    return {"success": True, **container.admin_auth.disable_2fa(ctx.admin, body.password, body.code, ip=ctx.ip)}


# ----------------------------------------------------------------- overview
@router.get("/overview")
def admin_overview(days: int = Query(14, ge=1, le=90), ctx: AdminContext = Depends(require_admin("overview"))):
    return {"success": True, **container.insights.overview(days)}


# -------------------------------------------------------------------- users
class StatusBody(BaseModel):
    status: Literal["active", "suspended", "banned"]
    reason: str = Field("", max_length=300)


class RoleBody(BaseModel):
    role: Literal["student", "parent", "counselor", "admin"]


class GrantBody(BaseModel):
    plan_id: str = Field("cap_season", max_length=48)
    days: Optional[int] = Field(None, ge=1, le=730)


class DeleteBody(BaseModel):
    confirm_email: str = Field(..., max_length=255)


class ChatsBody(BaseModel):
    reason: str = Field(..., max_length=300)


@router.get("/users")
def admin_users(q: str = Query("", max_length=120), role: str = Query("", max_length=16),
                status: str = Query("", max_length=16), provider: str = Query("", max_length=16),
                page: int = Query(1, ge=1, le=10_000), page_size: int = Query(25, ge=5, le=100),
                ctx: AdminContext = Depends(require_admin("users.view"))):
    return {"success": True, **container.user_admin.search(q, role, status, provider, page, page_size)}


@router.get("/users/{user_id}")
def admin_user_detail(user_id: str, ctx: AdminContext = Depends(require_admin("users.view"))):
    return {"success": True, **container.user_admin.detail(user_id)}


@router.post("/users/{user_id}/status")
def admin_user_status(user_id: str, body: StatusBody, ctx: AdminContext = Depends(require_admin("users.manage"))):
    return {"success": True, "user": container.user_admin.set_status(user_id, body.status, body.reason, ctx.id)}


@router.post("/users/{user_id}/logout")
def admin_user_logout(user_id: str, ctx: AdminContext = Depends(require_admin("users.manage"))):
    container.user_admin.force_logout(user_id, ctx.id)
    return {"success": True}


@router.post("/users/{user_id}/role")
def admin_user_role(user_id: str, body: RoleBody, ctx: AdminContext = Depends(require_admin("users.manage"))):
    if body.role == "admin" and ctx.admin["role"] != "super":
        raise AuthorizationError("Only the super admin can give the admin role.")
    return {"success": True, "user": container.user_admin.set_role(user_id, body.role, ctx.id)}


@router.get("/plans")
def admin_plans(ctx: AdminContext = Depends(require_admin("users.view"))):
    return {"success": True, "plans": container.subscription_service.plans()}


@router.post("/users/{user_id}/subscription")
def admin_user_grant(user_id: str, body: GrantBody, ctx: AdminContext = Depends(require_admin("users.manage"))):
    container.user_admin._user(user_id)
    status = container.subscription_service.grant(user_id, body.plan_id, days=body.days, granted_by=ctx.id)
    return {"success": True, "subscription": status}


@router.delete("/users/{user_id}/subscription")
def admin_user_cancel(user_id: str, ctx: AdminContext = Depends(require_admin("users.manage"))):
    container.user_admin._user(user_id)
    return {"success": True, "cancelled": container.subscription_service.cancel(user_id, by=ctx.id)}


@router.get("/users/{user_id}/export")
def admin_user_export(user_id: str, ctx: AdminContext = Depends(require_admin("users.manage"))):
    return {"success": True, "data": container.user_admin.export(user_id, ctx.id)}


@router.post("/users/{user_id}/delete")
def admin_user_delete(user_id: str, body: DeleteBody, ctx: AdminContext = Depends(require_admin("users.delete"))):
    container.user_admin.delete(user_id, body.confirm_email, ctx.id)
    return {"success": True}


@router.post("/users/{user_id}/chats")
def admin_user_chats(user_id: str, body: ChatsBody, ctx: AdminContext = Depends(require_admin("users.chats"))):
    return {"success": True, **container.user_admin.chats(user_id, body.reason, ctx.id)}


# ---------------------------------------------------- features + maintenance
class FeaturesBody(BaseModel):
    changes: Dict[str, Dict[str, bool]]


class MaintenanceBody(BaseModel):
    enabled: bool
    message: Optional[Dict[str, str]] = None


class AppVersionBody(BaseModel):
    min_version: Optional[str] = Field(None, max_length=20)
    latest_version: Optional[str] = Field(None, max_length=20)
    store_url_android: Optional[str] = Field(None, max_length=200)
    store_url_ios: Optional[str] = Field(None, max_length=200)


def _settings_meta(key: str) -> Dict:
    meta = container.app_config.repo.all_settings().get(key) or {}
    return {"updated_at": meta.get("updated_at"), "updated_by": meta.get("updated_by")}


@router.get("/features")
def admin_features(ctx: AdminContext = Depends(require_admin("flags"))):
    values = container.app_config.features()
    return {"success": True, **_settings_meta("features"),
            "features": [{"key": k, "label": label, **values[k]} for k, (label, _) in FEATURES.items()]}


@router.put("/features")
def admin_set_features(body: FeaturesBody, ctx: AdminContext = Depends(require_admin("flags"))):
    try:
        values = container.app_config.set_features(body.changes, ctx.id)
    except ValueError as e:
        raise ValidationError(str(e))
    changed = ", ".join(f"{k}:{'/'.join(p + ('=on' if v else '=off') for p, v in vals.items())}"
                        for k, vals in body.changes.items())
    container.admin_auth.audit("admin_features_changed", ctx.id, detail=changed, ip=ctx.ip)
    return {"success": True, "features": [{"key": k, "label": label, **values[k]} for k, (label, _) in FEATURES.items()]}


@router.get("/maintenance")
def admin_maintenance(ctx: AdminContext = Depends(require_admin("maintenance"))):
    return {"success": True, **container.app_config.maintenance(), **_settings_meta("maintenance"),
            "app_version": container.app_config.app_version()}


@router.put("/maintenance")
def admin_set_maintenance(body: MaintenanceBody, ctx: AdminContext = Depends(require_admin("maintenance"))):
    result = container.app_config.set_maintenance(body.enabled, body.message, ctx.id)
    container.admin_auth.audit("admin_maintenance_on" if body.enabled else "admin_maintenance_off", ctx.id, ip=ctx.ip)
    return {"success": True, **result}


@router.put("/app-version")
def admin_set_app_version(body: AppVersionBody, ctx: AdminContext = Depends(require_admin("maintenance"))):
    values = container.app_config.set_app_version(body.model_dump(exclude_none=True), ctx.id)
    container.admin_auth.audit("admin_app_version", ctx.id, detail=str(values)[:300], ip=ctx.ip)
    return {"success": True, "app_version": values}


# ------------------------------------------------------------ announcements
class AnnouncementBody(BaseModel):
    title: Dict[str, str]
    body: Dict[str, str]
    level: Literal["info", "warning", "success"] = "info"
    audience: Literal["all", "students", "parents", "web", "app"] = "all"
    starts_at: Optional[str] = Field(None, max_length=40)
    ends_at: Optional[str] = Field(None, max_length=40)


class ActiveBody(BaseModel):
    active: bool


@router.get("/announcements")
def admin_announcements(ctx: AdminContext = Depends(require_admin("announcements"))):
    return {"success": True, "announcements": container.app_config.repo.list_announcements()}


@router.post("/announcements")
def admin_create_announcement(body: AnnouncementBody, ctx: AdminContext = Depends(require_admin("announcements"))):
    try:
        ann = container.app_config.create_announcement(body.title, body.body, body.level, body.audience,
                                                       body.starts_at, body.ends_at, ctx.id)
    except ValueError as e:
        raise ValidationError(str(e))
    container.admin_auth.audit("admin_announcement_created", ctx.id, detail=f"{ann['id']}: {ann['title'].get('en')}",
                               ip=ctx.ip)
    return {"success": True, "announcement": ann}


@router.post("/announcements/{ann_id}/active")
def admin_toggle_announcement(ann_id: str, body: ActiveBody, ctx: AdminContext = Depends(require_admin("announcements"))):
    if not container.app_config.repo.set_announcement_active(ann_id, body.active):
        raise EntityNotFoundError("Announcement not found.")
    container.app_config.invalidate()
    container.admin_auth.audit("admin_announcement_" + ("shown" if body.active else "hidden"), ctx.id, detail=ann_id)
    return {"success": True}


@router.delete("/announcements/{ann_id}")
def admin_delete_announcement(ann_id: str, ctx: AdminContext = Depends(require_admin("announcements"))):
    if not container.app_config.repo.delete_announcement(ann_id):
        raise EntityNotFoundError("Announcement not found.")
    container.app_config.invalidate()
    container.admin_auth.audit("admin_announcement_deleted", ctx.id, detail=ann_id)
    return {"success": True}


# ------------------------------------------------------------ quality + data
class CacheBody(BaseModel):
    prefix: Optional[str] = Field(None, max_length=128)


@router.get("/quality")
def admin_quality(ctx: AdminContext = Depends(require_admin("quality"))):
    return {"success": True, **container.insights.quality()}


@router.get("/data")
def admin_data(ctx: AdminContext = Depends(require_admin("data"))):
    return {"success": True, **container.insights.data_status()}


@router.post("/data/cache/clear")
def admin_clear_cache(body: CacheBody, ctx: AdminContext = Depends(require_admin("data"))):
    try:
        from scripts.cache_service import get_cache_service
    except ImportError:  # pragma: no cover
        from cache_service import get_cache_service
    cache = get_cache_service()
    removed = cache.invalidate_prefix(body.prefix) if body.prefix else None
    if not body.prefix:
        cache.invalidate_all()
    container.admin_auth.audit("admin_cache_invalidate", ctx.id, detail=body.prefix or "*", ip=ctx.ip)
    return {"success": True, "removed": removed}


# -------------------------------------------------------------------- audit
@router.get("/audit")
def admin_audit(event: str = Query("", max_length=64), prefix: str = Query("", max_length=32),
                user_id: str = Query("", max_length=64), page: int = Query(1, ge=1, le=10_000),
                page_size: int = Query(50, ge=10, le=200), ctx: AdminContext = Depends(require_admin("audit"))):
    rows, total = container.app_config.repo.audit(event, user_id, prefix, limit=page_size, offset=(page - 1) * page_size)
    return {"success": True, "events": rows, "total": total, "page": page, "page_size": page_size}


# --------------------------------------------------------------------- team
class TeamCreateBody(BaseModel):
    username: str = Field(..., max_length=64)
    name: str = Field("", max_length=80)
    role: Literal["support", "content", "viewer"]
    password: str = Field(..., max_length=200)


class TeamUpdateBody(BaseModel):
    role: Optional[Literal["support", "content", "viewer"]] = None
    status: Optional[Literal["active", "disabled"]] = None
    password: Optional[str] = Field(None, max_length=200)
    reset_2fa: bool = False


@router.get("/team")
def admin_team(ctx: AdminContext = Depends(require_admin("team"))):
    return {"success": True, "admins": container.admin_auth.list_team(),
            "roles": {k: list(v) for k, v in ROLE_PERMISSIONS.items()}}


@router.post("/team")
def admin_team_create(body: TeamCreateBody, ctx: AdminContext = Depends(require_admin("team"))):
    return {"success": True, "admin": container.admin_auth.create_member(ctx.admin, body.username, body.name,
                                                                         body.role, body.password)}


@router.patch("/team/{admin_id}")
def admin_team_update(admin_id: str, body: TeamUpdateBody, ctx: AdminContext = Depends(require_admin("team"))):
    return {"success": True, "admin": container.admin_auth.update_member(
        ctx.admin, admin_id, role=body.role, status=body.status, password=body.password, reset_2fa=body.reset_2fa)}

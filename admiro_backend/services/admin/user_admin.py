# -*- coding: utf-8 -*-
"""User management from the admin panel: search, details, suspend / ban, end sessions, roles, plans, export, delete.

Ending sessions works at once: ``token_version`` is bumped (refresh tokens stop working) and a cut-off time is
put in the shared cache, so access tokens issued before it are refused until they would have expired anyway.
"""

import time
from typing import Any, Dict, Optional

from admiro_backend.config.settings import settings
from admiro_backend.core.exceptions import EntityNotFoundError, ValidationError
from admiro_backend.services.admin.admin_repository import AdminRepository

USER_STATUSES = ("active", "suspended", "banned")
USER_ROLES = ("student", "parent", "counselor")  # no "admin": only the ADMIN_EMAIL login is an admin


def session_cutoff_key(user_id: str) -> str:
    return f"auth:cutoff:{user_id}"


def _cache():
    try:
        from scripts.cache_service import get_cache_service
    except ImportError:  # pragma: no cover
        from cache_service import get_cache_service
    return get_cache_service()


def end_sessions(db, user_id: str) -> None:
    db.bump_token_version(user_id)
    _cache().set(session_cutoff_key(user_id), int(time.time()),
                 ttl_seconds=settings.ACCESS_TOKEN_MINUTES * 60 + 120)


def token_cut_off(claims: Dict[str, Any]) -> bool:
    """True when the token was issued before the user's sessions were ended."""
    try:
        cutoff = _cache().get(session_cutoff_key(claims.get("sub", "")))
    except Exception:
        return False
    if cutoff is None:
        return False
    try:
        return int(float(claims.get("iat", 0))) <= int(cutoff)
    except (TypeError, ValueError):
        return True


class UserAdminService:
    def __init__(self, db, subscription_service):
        self.db = db
        self.repo = AdminRepository(db)
        self.subscriptions = subscription_service

    def _user(self, user_id: str) -> Dict[str, Any]:
        user = self.db.get_user_by_id(user_id)
        if not user:
            raise EntityNotFoundError("User not found.")
        return user

    @staticmethod
    def public(user: Dict[str, Any]) -> Dict[str, Any]:
        out = {k: user.get(k) for k in ("id", "name", "email", "role", "status", "status_reason", "auth_provider",
                                        "created_at", "last_login_at", "consent_at")}
        return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in out.items()}

    def search(self, q: str, role: str, status: str, provider: str, page: int, page_size: int) -> Dict[str, Any]:
        rows, total = self.repo.search_users(q, role, status, provider, limit=page_size, offset=(page - 1) * page_size)
        for r in rows:
            try:
                r["plan_active"] = bool(self.subscriptions.status(r["id"], r.get("role") or "student").get("active"))
            except Exception:
                r["plan_active"] = False
        return {"users": rows, "total": total, "page": page, "page_size": page_size}

    def detail(self, user_id: str) -> Dict[str, Any]:
        user = self._user(user_id)
        profile = {}
        try:
            prof = self.db.get_student_profile(user_id) or {}
            personal, academic = prof.get("personal_info") or {}, prof.get("academic_info") or {}
            marks = prof.get("marks_info") or {}
            profile = {"city": personal.get("city") or personal.get("district"), "category": academic.get("category")
                       or personal.get("category"), "percentile": marks.get("percentile") or marks.get("cet_percentile"),
                       "language": personal.get("language"), "current_step": prof.get("current_step")}
            profile = {k: v for k, v in profile.items() if v not in (None, "")}
        except Exception:
            pass
        events, _ = self.repo.audit(user_id=user_id, limit=20)
        return {
            "user": self.public(user),
            "profile": profile,
            "subscription": self.subscriptions.status(user_id, user.get("role") or "student"),
            "activity": self.repo.user_activity(user_id),
            "recent_events": events,
        }

    def set_status(self, user_id: str, status: str, reason: str, by: str) -> Dict[str, Any]:
        if status not in USER_STATUSES:
            raise ValidationError("Status must be active, suspended or banned.")
        if status != "active" and not (reason or "").strip():
            raise ValidationError("Write a short reason; it is kept in the audit log.")
        user = self._user(user_id)
        self.db.set_user_status(user_id, status, reason if status != "active" else None)
        if status != "active":
            end_sessions(self.db, user_id)
        self.db.record_audit_event(f"admin_user_{status}", by, detail=f"{user_id} ({user['email']}): {reason or ''}"[:500])
        return self.public(self._user(user_id))

    def force_logout(self, user_id: str, by: str) -> None:
        self._user(user_id)
        end_sessions(self.db, user_id)
        self.db.record_audit_event("admin_user_logout", by, detail=user_id)

    def set_role(self, user_id: str, role: str, by: str) -> Dict[str, Any]:
        if role not in USER_ROLES:
            raise ValidationError("Unknown role.")
        self._user(user_id)
        self.db.set_user_role(user_id, role)
        end_sessions(self.db, user_id)  # the new role is in the next token
        self.db.record_audit_event("admin_role_change", by, detail=f"{user_id}->{role}")
        return self.public(self._user(user_id))

    def export(self, user_id: str, by: str) -> Dict[str, Any]:
        self._user(user_id)
        self.db.record_audit_event("admin_user_export", by, detail=user_id)
        return self.db.export_user_data(user_id)

    def delete(self, user_id: str, confirm_email: str, by: str) -> None:
        user = self._user(user_id)
        if (confirm_email or "").strip().lower() != (user["email"] or "").lower():
            raise ValidationError("Type the user's email address exactly to confirm deletion.")
        end_sessions(self.db, user_id)
        self.db.delete_user(user_id)
        self.db.record_audit_event("admin_user_deleted", by, detail=f"{user_id} ({user['email']})")

    def chats(self, user_id: str, reason: str, by: str, limit: int = 100) -> Dict[str, Any]:
        if len((reason or "").strip()) < 10:
            raise ValidationError("Write why you need to read this chat (at least 10 characters). It is audited.")
        self._user(user_id)
        self.db.record_audit_event("admin_chat_viewed", by, detail=f"{user_id}: {reason.strip()}"[:500])
        return {"messages": self.repo.user_chats(user_id, limit=limit)}

    @staticmethod
    def blocked_message(user: Optional[Dict[str, Any]]) -> Optional[str]:
        status = (user or {}).get("status") or "active"
        if status == "suspended":
            return "Your account is suspended. Contact Admiro support if you think this is a mistake."
        if status == "banned":
            return "This account has been closed by Admiro."
        return None

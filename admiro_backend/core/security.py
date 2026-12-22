# -*- coding: utf-8 -*-
"""
Authentication & authorization dependencies (RBAC).

* ``get_principal``      – optional: returns ``Principal`` or ``None`` (guest).
* ``require_user``       – 401 unless a valid, non-revoked access token is sent.
* ``require_roles(...)`` – 403 unless the principal has one of the roles.
* ``require_subscription`` – 401 without a valid token, 402 (``SUBSCRIPTION_REQUIRED``) without an
  active subscription. Guards every product endpoint; staff (admins, counsellors) are exempt.
* ``ensure_owner``       – tenant guard: the path user id must be the caller's
  own (admins may access any tenant for support purposes).
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional

from fastapi import Depends, Header, Query, Request

from admiro_backend.core.exceptions import AuthenticationError, AuthorizationError, SubscriptionRequiredError
from admiro_backend.core.logging_config import user_id_var

GUEST_ID = "guest"
STAFF_ROLES = ("admin", "counselor")


@dataclass
class Principal:
    user_id: str
    role: str = "student"
    email: Optional[str] = None
    name: Optional[str] = None
    claims: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_staff(self) -> bool:
        """Counsellors and admins: they work in the product for students and need no plan of their own."""
        return self.role in STAFF_ROLES


def _provider():
    from admiro_backend.container import container
    return container.token_provider


def effective_user_role(role: Optional[str]) -> str:
    """Student accounts can never be admins: an old ``admin`` user role counts as ``student``.
    Administrator access comes only from an admin-panel session (the ADMIN_EMAIL login)."""
    role = role or "student"
    return "student" if role == "admin" else role


def _admin_panel_principal(raw_token: str) -> Optional[Principal]:
    """An admin-panel token (ADMIN_EMAIL login) acting on the older admin API routes."""
    from admiro_backend.container import container
    try:
        admin, claims = container.admin_auth.session(raw_token)
    except Exception:
        return None
    if claims.get("setup_2fa"):
        return None  # finish two-step setup first
    role = "admin" if admin.get("role") == "super" else "admin_team"
    principal = Principal(user_id=admin["id"], role=role, email=admin.get("username"), name=admin.get("name"),
                          claims={**claims, "admin_panel": True})
    user_id_var.set(principal.user_id)
    return principal


def principal_from_token(raw_token: Optional[str]) -> Optional[Principal]:
    """Decode a raw token into a Principal. Raises AuthenticationError if invalid."""
    if not raw_token:
        return None
    claims = _provider().decode_token(raw_token)
    if not claims.get("demo"):
        from admiro_backend.services.admin.user_admin import token_cut_off
        if token_cut_off(claims):
            raise AuthenticationError("Your session has ended. Please log in again.")
    principal = Principal(
        user_id=claims["sub"],
        role=effective_user_role(claims.get("role")),
        email=claims.get("email"),
        name=claims.get("name"),
        claims=claims,
    )
    user_id_var.set(principal.user_id)
    return principal


def get_principal(
    request: Request,
    authorization: Optional[str] = Header(None),
    token: Optional[str] = Query(None, include_in_schema=False),
) -> Optional[Principal]:
    """Optional auth. A *present but invalid* token is an error (no silent downgrade to guest)."""
    raw = _provider().extract_token_from_header(authorization, token)
    principal = principal_from_token(raw)
    request.state.principal = principal
    return principal


def require_user(principal: Optional[Principal] = Depends(get_principal)) -> Principal:
    if principal is None:
        raise AuthenticationError("Authentication required. Please log in.")
    return principal


def require_roles(*roles: str) -> Callable[..., Principal]:
    """403 unless the caller has one of ``roles``. The ``admin`` role is held ONLY by an admin-panel session
    (the ADMIN_EMAIL login); student tokens never carry it (see ``effective_user_role``)."""
    def _guard(
        request: Request,
        authorization: Optional[str] = Header(None),
        token: Optional[str] = Query(None, include_in_schema=False),
    ) -> Principal:
        raw = _provider().extract_token_from_header(authorization, token)
        if "admin" in roles and raw:
            admin = _admin_panel_principal(raw)
            if admin is not None and admin.role in roles:
                request.state.principal = admin
                return admin
        principal = require_user(get_principal(request, authorization, token))
        if principal.role not in roles:
            raise AuthorizationError("You do not have permission to perform this action.")
        return principal
    return _guard


def require_subscription(principal: Principal = Depends(require_user)) -> Principal:
    from admiro_backend.config.settings import settings
    if not settings.SUBSCRIPTION_REQUIRED or principal.is_staff:
        return principal
    from admiro_backend.container import container
    if not container.subscription_service.is_active(principal.user_id):
        raise SubscriptionRequiredError(
            "An active Admiro subscription is required to use this feature. Choose a plan to continue."
        )
    return principal


def ensure_owner(principal: Principal, user_id: str) -> None:
    if principal.user_id != user_id and not principal.is_admin:
        raise AuthorizationError("Access denied. You cannot access another user's data.")

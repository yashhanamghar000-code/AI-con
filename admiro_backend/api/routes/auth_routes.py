# -*- coding: utf-8 -*-
from typing import Optional

from fastapi import APIRouter, Depends, Request

from admiro_backend.api.dependencies import (
    Principal, get_auth_service, get_client_ip, get_principal, require_user,
)
from admiro_backend.api.schemas.auth_schemas import (
    DeleteAccountRequest, ForgotPasswordRequest, GoogleLoginRequest, LoginRequest, LogoutRequest,
    RefreshRequest, RegisterRequest, ResetPasswordRequest,
)
from admiro_backend.config.settings import settings
from admiro_backend.core import metrics

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _subscription(user) -> dict:
    from admiro_backend.container import container
    uid = (user or {}).get("id")
    return container.subscription_service.status(uid, (user or {}).get("role", "student")) if uid else {"active": False}


def _auth_payload(message: str, user, tokens):
    return {
        "success": True,
        "message": message,
        "token": tokens["access_token"],          # backward-compatible field name
        "access_token": tokens["access_token"],
        "refresh_token": tokens["refresh_token"],
        "token_type": tokens["token_type"],
        "expires_in": tokens["expires_in"],
        "user": user,
        "subscription": _subscription(user),
    }


@router.post("/register", status_code=200)
def register_user(req: RegisterRequest, request: Request, auth_service=Depends(get_auth_service)):
    if not req.consent:
        from admiro_backend.core.exceptions import ValidationError
        raise ValidationError("You must accept the Privacy Policy and Terms to create an account.")
    user, tokens = auth_service.register_with_tokens(
        name=req.name, email=req.email, password=req.password, consent=req.consent, ip=get_client_ip(request)
    )
    if req.referral_code:
        from admiro_backend.container import container
        try:
            container.referral_service.record_signup(user["id"], req.referral_code)
        except Exception:  # an unknown code never blocks sign-up
            pass
    metrics.inc("admiro_auth_events_total", {"event": "register"})
    return _auth_payload("Account created successfully.", user, tokens)


@router.post("/login")
def login_user(req: LoginRequest, request: Request, auth_service=Depends(get_auth_service)):
    try:
        user, tokens = auth_service.login_with_tokens(email=req.email, password=req.password,
                                                      ip=get_client_ip(request))
    except Exception:
        metrics.inc("admiro_auth_events_total", {"event": "login_failed"})
        raise
    metrics.inc("admiro_auth_events_total", {"event": "login"})
    return _auth_payload("Login successful.", user, tokens)


@router.post("/google")
def google_login(req: GoogleLoginRequest, request: Request, auth_service=Depends(get_auth_service)):
    """Sign in or sign up with Google (ID token from the web button or the mobile Google Sign-In).

    409 ``google_link_required``: an account with this email already exists; send its ``password`` once to link.
    """
    try:
        user, tokens, created = auth_service.google_login(req.id_token, consent=req.consent, password=req.password,
                                                          ip=get_client_ip(request))
    except Exception:
        metrics.inc("admiro_auth_events_total", {"event": "google_failed"})
        raise
    if created and req.referral_code:
        from admiro_backend.container import container
        try:
            container.referral_service.record_signup(user["id"], req.referral_code)
        except Exception:  # an unknown code never blocks sign-up
            pass
    metrics.inc("admiro_auth_events_total", {"event": "google_register" if created else "google_login"})
    payload = _auth_payload("Account created successfully." if created else "Login successful.", user, tokens)
    payload["created"] = created
    return payload


@router.post("/refresh")
def refresh_tokens(req: RefreshRequest, auth_service=Depends(get_auth_service)):
    user, tokens = auth_service.refresh(req.refresh_token)
    metrics.inc("admiro_auth_events_total", {"event": "refresh"})
    return _auth_payload("Token refreshed.", user, tokens)


@router.post("/logout")
def logout_user(req: Optional[LogoutRequest] = None, principal: Optional[Principal] = Depends(get_principal),
                auth_service=Depends(get_auth_service)):
    req = req or LogoutRequest()
    auth_service.logout(principal.claims if principal else None, refresh_token=req.refresh_token,
                        everywhere=req.everywhere)
    metrics.inc("admiro_auth_events_total", {"event": "logout"})
    return {"success": True, "message": "Logged out."}


@router.get("/me")
def get_authenticated_profile(principal: Principal = Depends(require_user), auth_service=Depends(get_auth_service)):
    me = auth_service.describe(principal.claims)
    if isinstance(me, dict):
        from admiro_backend.container import container
        me["subscription"] = container.subscription_service.status(principal.user_id, principal.role)
    return me


@router.get("/me/export")
def export_my_data(principal: Principal = Depends(require_user), auth_service=Depends(get_auth_service)):
    """DPDP Act: data portability — everything we store about the caller."""
    return {"success": True, "data": auth_service.export_account(principal.user_id)}


@router.delete("/me")
def delete_my_account(req: DeleteAccountRequest, request: Request, principal: Principal = Depends(require_user),
                      auth_service=Depends(get_auth_service)):
    """DPDP Act: right to erasure. Requires password re-confirmation."""
    auth_service.delete_account(principal.user_id, req.password, ip=get_client_ip(request),
                                google_id_token=req.google_id_token)
    auth_service.logout(principal.claims)
    return {"success": True, "message": "Your account and all associated data have been deleted."}


@router.post("/password/forgot")
def forgot_password(req: ForgotPasswordRequest, request: Request, auth_service=Depends(get_auth_service)):
    token = auth_service.request_password_reset(req.email, ip=get_client_ip(request))
    body = {"success": True,
            "message": "If an account exists for that email, a reset link has been sent."}
    if token and not settings.is_production and not settings.SMTP_HOST:
        body["debug_reset_token"] = token  # local development only
    return body


@router.post("/password/reset")
def reset_password(req: ResetPasswordRequest, request: Request, auth_service=Depends(get_auth_service)):
    auth_service.reset_password(req.token, req.new_password, ip=get_client_ip(request))
    return {"success": True, "message": "Password updated. Please log in again."}

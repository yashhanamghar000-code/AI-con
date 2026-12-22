# -*- coding: utf-8 -*-
"""
Authentication Domain Service.

Registration, login, refresh-token rotation, logout/revocation, password reset,
role resolution (RBAC) and DPDP account export/deletion.
"""

import hashlib
import logging
import uuid
from typing import Any, Dict, Optional, Tuple

from admiro_backend.config.settings import settings
from admiro_backend.core.exceptions import (
    AuthenticationError,
    ConflictError,
    EntityNotFoundError,
    GoogleLinkRequiredError,
    ValidationError,
)
from admiro_backend.core.interfaces.auth_interface import IPasswordHasher, ITokenProvider
from admiro_backend.core.interfaces.repository_interface import IUserRepository

logger = logging.getLogger("admiro.auth")

# User account roles. There is no "admin" user role: admin access comes only from the ADMIN_EMAIL login.
ROLES = ("student", "parent", "counselor")


def _public_user(user: Dict[str, Any]) -> Dict[str, Any]:
    created = user.get("created_at")
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user.get("role") or "student",
        "created_at": str(created) if created is not None else None,
        "auth_provider": user.get("auth_provider") or "password",
    }


class AuthService:
    """Manages user authentication, token issuance and account lifecycle."""

    def __init__(self, user_repo: IUserRepository, hasher: IPasswordHasher, token_provider: ITokenProvider,
                 email_service=None):
        self.user_repo = user_repo
        self.hasher = hasher
        self.token_provider = token_provider
        self.email_service = email_service

    # ------------------------------------------------------------- internals
    def _role_for(self, user: Dict[str, Any]) -> str:
        # Never derive privileges from the email address or ADMIN_USER_IDS; an old "admin" role counts as student.
        role = user.get("role") or "student"
        return role if role in ROLES else "student"

    def _claims(self, user: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "sub": user["id"],
            "email": user["email"],
            "name": user["name"],
            "role": self._role_for(user),
            "tv": int(user.get("token_version") or 0),
        }

    def issue_tokens(self, user: Dict[str, Any]) -> Dict[str, str]:
        claims = self._claims(user)
        return {
            "access_token": self.token_provider.create_access_token(claims),
            "refresh_token": self.token_provider.create_refresh_token(claims),
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_MINUTES * 60,
        }

    @staticmethod
    def _ensure_active(user: Dict[str, Any]) -> None:
        from admiro_backend.services.admin.user_admin import UserAdminService
        message = UserAdminService.blocked_message(user)
        if message:
            raise AuthenticationError(message)

    def _validate_password(self, password: str) -> None:
        if len(password or "") < settings.PASSWORD_MIN_LENGTH:
            raise ValidationError(f"Password must be at least {settings.PASSWORD_MIN_LENGTH} characters long.")
        if password.isdigit() or password.isalpha():
            raise ValidationError("Password must contain both letters and numbers.")

    @staticmethod
    def _fingerprint(password_hash: str) -> str:
        return hashlib.sha256(password_hash.encode("utf-8")).hexdigest()[:16]

    def _db(self):
        return getattr(self.user_repo, "db", None)

    def _audit(self, event: str, user_id: Optional[str], ip: Optional[str] = None, detail: str = "") -> None:
        db = self._db()
        if db is not None and hasattr(db, "record_audit_event"):
            db.record_audit_event(event, user_id=user_id, ip=ip, detail=detail)

    # ------------------------------------------------------------ public API
    def register(self, name: str, email: str, password: str, consent: bool = True,
                 ip: Optional[str] = None) -> Tuple[Dict[str, Any], str]:
        user, tokens = self.register_with_tokens(name, email, password, consent=consent, ip=ip)
        return user, tokens["access_token"]

    def register_with_tokens(self, name: str, email: str, password: str, consent: bool = True,
                             ip: Optional[str] = None) -> Tuple[Dict[str, Any], Dict[str, str]]:
        email_clean = email.strip().lower()
        self._validate_password(password)
        if self.user_repo.get_by_email(email_clean):
            raise ConflictError("An account with this email address already exists. Please log in.")

        user_id = f"user_{uuid.uuid4().hex[:12]}"
        password_hash = self.hasher.hash_password(password)
        try:
            user = self.user_repo.create(user_id=user_id, email=email_clean, name=name.strip(),
                                         password_hash=password_hash, consent=consent)
        except TypeError:  # repositories without consent support
            user = self.user_repo.create(user_id=user_id, email=email_clean, name=name.strip(),
                                         password_hash=password_hash)
        self._audit("register", user_id, ip)
        return _public_user({**user, "role": self._role_for(user)}), self.issue_tokens(user)

    def login(self, email: str, password: str, ip: Optional[str] = None) -> Tuple[Dict[str, Any], str]:
        user, tokens = self.login_with_tokens(email, password, ip=ip)
        return user, tokens["access_token"]

    def login_with_tokens(self, email: str, password: str,
                          ip: Optional[str] = None) -> Tuple[Dict[str, Any], Dict[str, str]]:
        email_clean = email.strip().lower()
        user = self.user_repo.get_by_email(email_clean)
        if user and str(user.get("password_hash") or "").startswith("!google"):
            self._audit("login_failed", user["id"], ip, detail="google-only account")
            raise AuthenticationError("This account signs in with Google. Use \"Continue with Google\".")
        if not user or not self.hasher.verify_password(password, user["password_hash"]):
            self._audit("login_failed", user["id"] if user else None, ip, detail=email_clean)
            raise AuthenticationError("Invalid email or password.")
        if (user.get("status") or "active") != "active":
            self._audit("login_blocked", user["id"], ip, detail=user.get("status") or "")
            self._ensure_active(user)

        db = self._db()
        if hasattr(self.hasher, "needs_rehash") and self.hasher.needs_rehash(user["password_hash"]) and db is not None:
            try:
                db.update_password(user["id"], self.hasher.hash_password(password), bump_token_version=False)
                logger.info("Upgraded password hash for user %s", user["id"])
            except Exception as e:
                logger.warning("Password rehash failed for %s: %s", user["id"], e)
        if db is not None and hasattr(db, "touch_last_login"):
            db.touch_last_login(user["id"])
        self._audit("login", user["id"], ip)
        return _public_user({**user, "role": self._role_for(user)}), self.issue_tokens(user)

    def google_login(self, id_token: str, consent: bool = False, password: Optional[str] = None,
                     ip: Optional[str] = None, verifier=None) -> Tuple[Dict[str, Any], Dict[str, str], bool]:
        """Sign in or sign up with a Google ID token. Returns (user, tokens, created).

        An email that already has a password account is linked only after that password is confirmed once:
        sign-up does not verify email ownership, so someone else could have registered the address first.
        """
        from admiro_backend.services.auth.google_auth import unusable_password_hash, verify_google
        g = verify_google(id_token, verifier)
        db = self._db()
        user = db.get_user_by_google_sub(g["sub"]) if db is not None else None
        created = False
        if user is None:
            existing = self.user_repo.get_by_email(g["email"])
            if existing is not None:
                if existing.get("google_sub") and existing["google_sub"] != g["sub"]:
                    raise ConflictError("This email is already linked to a different Google account.")
                if not password:
                    raise GoogleLinkRequiredError(
                        "An Admiro account with this email already exists. Enter its password once to link Google.")
                if not self.hasher.verify_password(password, existing["password_hash"]):
                    self._audit("google_link_failed", existing["id"], ip)
                    raise AuthenticationError("That password is not right for this account.")
                self._ensure_active(existing)
                db.link_google(existing["id"], g["sub"])
                self._audit("google_linked", existing["id"], ip)
                user = self.user_repo.get_by_id(existing["id"])
            else:
                if not consent:
                    raise ValidationError("You must accept the Privacy Policy and Terms to create an account.")
                user_id = f"user_{uuid.uuid4().hex[:12]}"
                user = db.create_user(user_id=user_id, name=g["name"], email=g["email"],
                                      password_hash=unusable_password_hash(), role="student", consent=True,
                                      auth_provider="google", google_sub=g["sub"])
                self._audit("register_google", user_id, ip)
                created = True
        self._ensure_active(user)
        if db is not None and hasattr(db, "touch_last_login"):
            db.touch_last_login(user["id"])
        self._audit("login_google", user["id"], ip)
        return _public_user({**user, "role": self._role_for(user)}), self.issue_tokens(user), created

    def refresh(self, refresh_token: str) -> Tuple[Dict[str, Any], Dict[str, str]]:
        from admiro_backend.services.auth.token_service import REFRESH
        payload = self.token_provider.decode_token(refresh_token, expected_type=REFRESH)
        user = self.user_repo.get_by_id(payload["sub"])
        if not user:
            raise AuthenticationError("Account no longer exists.")
        if int(user.get("token_version") or 0) != int(payload.get("tv", 0)):
            raise AuthenticationError("Session has been invalidated. Please log in again.")
        self._ensure_active(user)
        # Rotation: the presented refresh token can never be used again.
        self.token_provider.revoke(payload)
        return _public_user({**user, "role": self._role_for(user)}), self.issue_tokens(user)

    def logout(self, access_payload: Optional[Dict[str, Any]], refresh_token: Optional[str] = None,
               everywhere: bool = False) -> None:
        if access_payload:
            self.token_provider.revoke(access_payload)
        if refresh_token:
            try:
                from admiro_backend.services.auth.token_service import REFRESH
                self.token_provider.revoke(self.token_provider.decode_token(refresh_token, expected_type=REFRESH))
            except AuthenticationError:
                pass
        if everywhere and access_payload and self._db() is not None:
            self._db().bump_token_version(access_payload["sub"])

    def request_password_reset(self, email: str, ip: Optional[str] = None) -> Optional[str]:
        """Always succeeds from the caller's view (no account enumeration). Returns token for tests/dev."""
        user = self.user_repo.get_by_email(email.strip().lower())
        if not user:
            return None
        token = self.token_provider.create_reset_token(user["id"], self._fingerprint(user["password_hash"]))
        link = f"{settings.PUBLIC_APP_URL}/reset-password?token={token}"
        if self.email_service is not None:
            self.email_service.send(
                to=user["email"],
                subject="Reset your Admiro password",
                body=(f"Hi {user['name']},\n\nUse this link to reset your password "
                      f"(valid {settings.PASSWORD_RESET_MINUTES} minutes):\n{link}\n\n"
                      "If you did not request this, ignore this email."),
            )
        self._audit("password_reset_requested", user["id"], ip)
        return token

    def reset_password(self, token: str, new_password: str, ip: Optional[str] = None) -> None:
        from admiro_backend.services.auth.token_service import RESET
        payload = self.token_provider.decode_token(token, expected_type=RESET)
        user = self.user_repo.get_by_id(payload["sub"])
        if not user or payload.get("fp") != self._fingerprint(user["password_hash"]):
            raise AuthenticationError("Reset link is invalid or has already been used.")
        self._validate_password(new_password)
        self._db().update_password(user["id"], self.hasher.hash_password(new_password), bump_token_version=True)
        self.token_provider.revoke(payload)
        self._audit("password_reset", user["id"], ip)

    def delete_account(self, user_id: str, password: str, ip: Optional[str] = None,
                       google_id_token: Optional[str] = None, verifier=None) -> None:
        user = self.user_repo.get_by_id(user_id)
        if not user:
            raise EntityNotFoundError("User not found.")
        if google_id_token and user.get("google_sub"):
            # Google-only accounts have no password: a fresh Google sign-in confirms instead.
            from admiro_backend.services.auth.google_auth import verify_google
            if verify_google(google_id_token, verifier)["sub"] != user["google_sub"]:
                raise AuthenticationError("Confirm with the Google account linked to Admiro.")
        elif not self.hasher.verify_password(password or "", user["password_hash"]):
            raise AuthenticationError("Password confirmation failed.")
        self._db().delete_user(user_id)
        self._audit("account_deleted", user_id, ip)

    def export_account(self, user_id: str) -> Dict[str, Any]:
        return self._db().export_user_data(user_id)

    def verify_token(self, token: str) -> Dict[str, Any]:
        return self.token_provider.decode_token(token)

    def get_current_user(self, raw_token: str) -> Dict[str, Any]:
        return self.describe(self.verify_token(raw_token))

    def describe(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Public view of the authenticated user behind verified token claims."""
        user_id = payload["sub"]
        user = self.user_repo.get_by_id(user_id)
        if not user:
            if user_id == "user_demo" and payload.get("demo"):
                return {
                    "is_authenticated": True,
                    "user": {"id": "user_demo", "name": payload.get("name", "Demo Student"),
                             "email": payload.get("email", "demo@example.com"), "role": "student"},
                    "claims": payload,
                }
            raise EntityNotFoundError("User not found.")
        return {"is_authenticated": True, "user": _public_user({**user, "role": self._role_for(user)}),
                "claims": payload}

# -*- coding: utf-8 -*-
"""
Admin panel accounts: login with lockout, two-step codes (TOTP), admin sessions and the admin team.

Admin accounts are separate from app users (table ``admin_accounts``) and use their own token type
(``typ=admin``), so an admin session can never be used as a student session or the other way round.
Every request re-reads the account, so disabling an admin or changing a password ends their session at once.

The administrator login comes ONLY from the server environment: ``ADMIN_EMAIL`` + ``ADMIN_PASSWORD_HASH``
(or a plain ``ADMIN_PASSWORD``, hashed in memory). At start-up and before every login the stored super admin
account is brought in line with the environment, so changing the environment changes the login and ends old
sessions. Without those variables nobody can log in as admin. Extra team logins work only with
``ADMIN_TEAM_ENABLED=true``. Plain passwords are never stored, logged or returned.
"""

import hashlib

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from admiro_backend.config.settings import settings
from admiro_backend.core.exceptions import AuthenticationError, AuthorizationError, ConflictError, ValidationError
from admiro_backend.services.admin import totp
from admiro_backend.services.admin.admin_repository import AdminRepository, utcnow

logger = logging.getLogger("admiro.admin")

ADMIN = "admin"
ADMIN_MFA = "admin_mfa"

PERMISSIONS = ("overview", "users.view", "users.manage", "users.delete", "users.chats", "flags", "maintenance",
               "announcements", "quality", "data", "audit", "team")
ROLE_PERMISSIONS: Dict[str, Tuple[str, ...]] = {
    "super": PERMISSIONS,
    "support": ("overview", "users.view", "users.manage", "quality"),
    "content": ("overview", "announcements", "quality", "data"),
    "viewer": ("overview", "users.view", "quality", "data"),
}
TEAM_ROLES = ("support", "content", "viewer")  # roles the super admin can give; there is only one super admin
ADMIN_PASSWORD_MIN = 10


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def public_admin(a: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": a["id"], "username": a["username"], "name": a["name"], "role": a["role"], "status": a["status"],
        "two_factor": bool(a.get("totp_enabled")), "last_login_at": a.get("last_login_at"),
        "created_at": a.get("created_at"), "created_by": a.get("created_by"),
        "permissions": list(ROLE_PERMISSIONS.get(a["role"], ())),
    }


class AdminAuthService:
    def __init__(self, db, hasher, token_provider):
        self.db = db
        self.repo = AdminRepository(db)
        self.hasher = hasher
        self.tokens = token_provider
        self._dummy_hash: Optional[str] = None

    # -------------------------------------------------------------- helpers
    def audit(self, event: str, admin_id: Optional[str], detail: str = "", ip: Optional[str] = None) -> None:
        self.db.record_audit_event(event, user_id=admin_id, ip=ip, detail=detail)

    def validate_password(self, password: str, username: str = "") -> None:
        if len(password or "") < ADMIN_PASSWORD_MIN:
            raise ValidationError(f"Admin passwords need at least {ADMIN_PASSWORD_MIN} characters.")
        if password.isdigit() or password.isalpha():
            raise ValidationError("Admin passwords need both letters and numbers.")
        if username and username.lower() in password.lower():
            raise ValidationError("The password must not contain the username.")

    # ---------------------------------------------------- environment login
    @staticmethod
    def env_configured() -> bool:
        return bool(settings.ADMIN_EMAIL and (settings.ADMIN_PASSWORD_HASH or settings.ADMIN_PASSWORD))

    def _super_row(self) -> Optional[Dict[str, Any]]:
        rows = [a for a in self.repo.list_admins() if a.get("role") == "super"]
        return rows[0] if rows else None

    def _env_matches(self, row: Dict[str, Any]) -> bool:
        """True when the stored password is the one in the environment."""
        if settings.ADMIN_PASSWORD_HASH:
            return row.get("password_hash") == settings.ADMIN_PASSWORD_HASH
        return self.hasher.verify_password(settings.ADMIN_PASSWORD, row.get("password_hash") or "")

    def ensure_super_admin(self) -> Optional[Dict[str, Any]]:
        """Bring the one administrator account in line with ADMIN_EMAIL / ADMIN_PASSWORD(_HASH)."""
        if not self.env_configured():
            return None
        email = settings.ADMIN_EMAIL
        pw_hash = settings.ADMIN_PASSWORD_HASH
        if pw_hash and not pw_hash.startswith("pbkdf2_sha256$"):
            logger.error("ADMIN_PASSWORD_HASH is not a hash. Make one with: python scripts/manage_admins.py hash")
            return None
        if not pw_hash:
            try:
                self.validate_password(settings.ADMIN_PASSWORD)
            except ValidationError as e:
                logger.error("ADMIN_PASSWORD is too weak, so admin login is off: %s", e)
                return None
        # The environment rarely changes: skip the (slow) password check when nothing changed since last time.
        fingerprint = hashlib.sha256(f"{email}|{pw_hash}|{settings.ADMIN_PASSWORD}".encode("utf-8")).hexdigest()
        row = self._super_row()
        if row is not None and getattr(self, "_synced", None) == (fingerprint, row["id"], row.get("password_hash")):
            return row
        if row is None:
            taken = self.repo.get_admin_by_username(email)
            if taken is not None:  # a team login already uses that email: it becomes the administrator
                row = taken
                self.repo.update_admin(row["id"], role="super")
            else:
                admin_id = f"adm_{uuid.uuid4().hex[:12]}"
                self.repo.create_admin(admin_id, email, "Administrator", pw_hash or self.hasher.hash_password(settings.ADMIN_PASSWORD),
                                       "super", created_by="environment")
                self.audit("admin_super_created", admin_id, detail=email)
                row = self.repo.get_admin(admin_id)
        changes: Dict[str, Any] = {}
        notes = []
        if row["username"] != email:
            other = self.repo.get_admin_by_username(email)
            if other is not None and other["id"] != row["id"]:
                self.repo.update_admin(other["id"], bump_token_version=True, status="disabled",
                                       username=f"{other['username']}.old.{uuid.uuid4().hex[:4]}")
            changes["username"] = email
            notes.append("email changed")
        if not self._env_matches(row):
            changes.update(password_hash=pw_hash or self.hasher.hash_password(settings.ADMIN_PASSWORD),
                           failed_attempts=0, locked_until=None)
            notes.append("password changed")
        if row.get("status") != "active":
            changes["status"] = "active"
        if settings.ADMIN_RESET_2FA and (row.get("totp_enabled") or row.get("totp_secret")):
            changes.update(totp_enabled=0, totp_secret=None)
            notes.append("2FA reset")
            logger.warning("Admin two-step login cleared by ADMIN_RESET_2FA. Remove that variable now.")
        if changes:
            self.repo.update_admin(row["id"], bump_token_version=True, **changes)
            self.audit("admin_super_synced", row["id"], detail="from environment: " + (", ".join(notes) or "re-enabled"))
            row = self.repo.get_admin(row["id"])
        self._synced = (fingerprint, row["id"], row.get("password_hash"))
        return row

    def _may_log_in(self, admin: Dict[str, Any]) -> bool:
        """Only the environment's administrator; team logins only when ADMIN_TEAM_ENABLED is on."""
        if admin.get("role") == "super":
            return self.env_configured() and admin.get("username") == settings.ADMIN_EMAIL
        return settings.ADMIN_TEAM_ENABLED

    def _issue(self, admin: Dict[str, Any], mfa_ok: bool) -> Dict[str, Any]:
        setup_required = settings.ADMIN_REQUIRE_2FA and not admin.get("totp_enabled")
        claims = {"sub": admin["id"], "adm_role": admin["role"], "tv": int(admin.get("token_version") or 0),
                  "mfa": mfa_ok, "setup_2fa": setup_required}
        token = self.tokens._encode(claims, timedelta(minutes=settings.ADMIN_SESSION_MINUTES), ADMIN)
        return {"token": token, "expires_in": settings.ADMIN_SESSION_MINUTES * 60, "admin": public_admin(admin),
                "two_factor_setup_required": setup_required}

    def _locked_minutes(self, admin: Dict[str, Any]) -> int:
        until = admin.get("locked_until")
        if not until:
            return 0
        try:
            left = (datetime.fromisoformat(str(until)) - _now()).total_seconds()
        except ValueError:
            return 0
        return max(0, int(left // 60) + 1) if left > 0 else 0

    def _fail(self, admin: Dict[str, Any], ip: Optional[str]) -> None:
        failed = int(admin.get("failed_attempts") or 0) + 1
        if failed >= settings.ADMIN_MAX_FAILED_LOGINS:
            until = (_now() + timedelta(minutes=settings.ADMIN_LOCK_MINUTES)).isoformat()
            self.repo.update_admin(admin["id"], failed_attempts=0, locked_until=until)
            self.audit("admin_locked", admin["id"], detail=f"{failed} wrong passwords", ip=ip)
        else:
            self.repo.update_admin(admin["id"], failed_attempts=failed)

    # ---------------------------------------------------------------- login
    def login(self, username: str, password: str, ip: Optional[str] = None) -> Dict[str, Any]:
        self.ensure_super_admin()
        username = (username or "").strip().lower()
        admin = self.repo.get_admin_by_username(username) if username else None
        if admin is not None and not self._may_log_in(admin):
            admin = None  # same answer and timing as an unknown login
        if admin is None:
            if self._dummy_hash is None:
                self._dummy_hash = self.hasher.hash_password(uuid.uuid4().hex)
            self.hasher.verify_password(password or "", self._dummy_hash)  # same timing as a real check
            self.audit("admin_login_failed", None, detail=(username or "")[:64], ip=ip)
            raise AuthenticationError("Wrong admin email or password.")
        minutes = self._locked_minutes(admin)
        if minutes:
            raise AuthenticationError(f"Too many wrong passwords. This account is locked for {minutes} more minute(s).")
        if not self.hasher.verify_password(password or "", admin["password_hash"]):
            self._fail(admin, ip)
            self.audit("admin_login_failed", admin["id"], detail=admin["username"], ip=ip)
            raise AuthenticationError("Wrong admin email or password.")
        if admin["status"] != "active":
            self.audit("admin_login_blocked", admin["id"], detail="account disabled", ip=ip)
            raise AuthenticationError("This admin account is disabled.")
        self.repo.update_admin(admin["id"], failed_attempts=0, locked_until=None)
        if admin.get("totp_enabled"):
            mfa_token = self.tokens._encode({"sub": admin["id"], "tv": int(admin.get("token_version") or 0)},
                                            timedelta(minutes=5), ADMIN_MFA)
            return {"two_factor_required": True, "mfa_token": mfa_token}
        return self._finish_login(admin, mfa_ok=False, ip=ip)

    def _finish_login(self, admin: Dict[str, Any], mfa_ok: bool, ip: Optional[str]) -> Dict[str, Any]:
        self.repo.update_admin(admin["id"], last_login_at=utcnow())
        self.audit("admin_login", admin["id"], detail=admin["username"] + (" (2FA)" if mfa_ok else ""), ip=ip)
        return {"two_factor_required": False, **self._issue(self.repo.get_admin(admin["id"]), mfa_ok)}

    def _check_code(self, admin: Dict[str, Any], code: str) -> bool:
        step = totp.verify(admin.get("totp_secret") or "", code)
        if step is None:
            return False
        key = f"admin:totp:{admin['id']}:{step}"
        cache = self.tokens.cache
        if cache.get(key) is not None:
            return False  # the same code cannot be used twice
        cache.set(key, 1, ttl_seconds=120)
        return True

    def login_second_step(self, mfa_token: str, code: str, ip: Optional[str] = None) -> Dict[str, Any]:
        payload = self.tokens.decode_token(mfa_token, expected_type=ADMIN_MFA)
        admin = self.repo.get_admin(payload["sub"])
        if (not admin or admin["status"] != "active" or not self._may_log_in(admin)
                or int(admin.get("token_version") or 0) != int(payload.get("tv", -1))):
            raise AuthenticationError("Please log in again.")
        minutes = self._locked_minutes(admin)
        if minutes:
            raise AuthenticationError(f"Too many wrong codes. This account is locked for {minutes} more minute(s).")
        if not self._check_code(admin, code):
            self._fail(admin, ip)
            self.audit("admin_2fa_failed", admin["id"], ip=ip)
            raise AuthenticationError("Wrong or expired code. Use the newest code from your authenticator app.")
        self.tokens.revoke(payload)
        self.repo.update_admin(admin["id"], failed_attempts=0)
        return self._finish_login(admin, mfa_ok=True, ip=ip)

    def session(self, raw_token: Optional[str]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Validate an admin token against the live account. Returns (admin, claims)."""
        if not raw_token:
            raise AuthenticationError("Admin login required.")
        claims = self.tokens.decode_token(raw_token, expected_type=ADMIN)
        self.ensure_super_admin()
        admin = self.repo.get_admin(claims["sub"])
        if not admin or admin["status"] != "active" or not self._may_log_in(admin):
            raise AuthenticationError("This admin login is not allowed. Please log in again.")
        if int(admin.get("token_version") or 0) != int(claims.get("tv", -1)):
            raise AuthenticationError("Your admin session ended. Please log in again.")
        return admin, claims

    def logout(self, claims: Dict[str, Any]) -> None:
        self.tokens.revoke(claims)
        self.audit("admin_logout", claims.get("sub"))

    # ------------------------------------------------------------ own account
    def change_password(self, admin: Dict[str, Any], current: str, new: str, ip: Optional[str] = None) -> Dict[str, Any]:
        if admin.get("role") == "super":
            raise AuthorizationError("The admin password is set on the server (ADMIN_PASSWORD or ADMIN_PASSWORD_HASH). "
                                     "Change it there and restart the server.")
        if not self.hasher.verify_password(current or "", admin["password_hash"]):
            raise AuthenticationError("The current password is wrong.")
        if current == new:
            raise ValidationError("Choose a password different from the current one.")
        self.validate_password(new, admin["username"])
        self.repo.update_admin(admin["id"], bump_token_version=True, password_hash=self.hasher.hash_password(new))
        self.audit("admin_password_changed", admin["id"], ip=ip)
        return self._issue(self.repo.get_admin(admin["id"]), mfa_ok=bool(admin.get("totp_enabled")))

    def start_2fa_setup(self, admin: Dict[str, Any]) -> Dict[str, Any]:
        if admin.get("totp_enabled"):
            raise ConflictError("Two-step login is already on. Turn it off first to move it to a new phone.")
        secret = totp.new_secret()
        self.repo.update_admin(admin["id"], totp_secret=secret)
        return {"secret": secret, "otpauth_url": totp.provisioning_uri(secret, admin["username"])}

    def enable_2fa(self, admin: Dict[str, Any], code: str, ip: Optional[str] = None) -> Dict[str, Any]:
        admin = self.repo.get_admin(admin["id"])
        if not admin.get("totp_secret"):
            raise ValidationError("Start the setup first.")
        if not self._check_code(admin, code):
            raise ValidationError("That code did not match. Check the time on your phone and try the newest code.")
        self.repo.update_admin(admin["id"], bump_token_version=True, totp_enabled=1)
        self.audit("admin_2fa_enabled", admin["id"], ip=ip)
        return self._issue(self.repo.get_admin(admin["id"]), mfa_ok=True)

    def disable_2fa(self, admin: Dict[str, Any], password: str, code: str, ip: Optional[str] = None) -> Dict[str, Any]:
        if not admin.get("totp_enabled"):
            raise ValidationError("Two-step login is not on.")
        if not self.hasher.verify_password(password or "", admin["password_hash"]) or not self._check_code(admin, code):
            raise AuthenticationError("Password or code is wrong.")
        self.repo.update_admin(admin["id"], bump_token_version=True, totp_enabled=0, totp_secret=None)
        self.audit("admin_2fa_disabled", admin["id"], ip=ip)
        return self._issue(self.repo.get_admin(admin["id"]), mfa_ok=False)

    # ------------------------------------------------------------------ team
    def list_team(self) -> List[Dict[str, Any]]:
        return [public_admin(a) for a in self.repo.list_admins()]

    def _team_member(self, admin_id: str) -> Dict[str, Any]:
        target = self.repo.get_admin(admin_id)
        if not target:
            from admiro_backend.core.exceptions import EntityNotFoundError
            raise EntityNotFoundError("Admin not found.")
        if target["role"] == "super":
            raise AuthorizationError("The super admin account cannot be changed from the team page.")
        return target

    def create_member(self, by: Dict[str, Any], username: str, name: str, role: str, password: str) -> Dict[str, Any]:
        if not settings.ADMIN_TEAM_ENABLED:
            raise AuthorizationError("Team logins are off. Only the admin email set on the server can log in "
                                     "(set ADMIN_TEAM_ENABLED=true to allow team logins).")
        username = (username or "").strip().lower()
        if role not in TEAM_ROLES:
            raise ValidationError("Role must be one of: " + ", ".join(TEAM_ROLES))
        if not username or len(username) < 3 or not all(c.isalnum() or c in "._-" for c in username):
            raise ValidationError("Usernames use 3+ letters, numbers, dots, dashes or underscores.")
        if self.repo.get_admin_by_username(username):
            raise ConflictError("That username is taken.")
        self.validate_password(password, username)
        admin_id = f"adm_{uuid.uuid4().hex[:12]}"
        self.repo.create_admin(admin_id, username, (name or username).strip()[:80], self.hasher.hash_password(password),
                               role, created_by=by["id"])
        self.audit("admin_team_created", by["id"], detail=f"{username} as {role}")
        return public_admin(self.repo.get_admin(admin_id))

    def update_member(self, by: Dict[str, Any], admin_id: str, role: Optional[str] = None,
                      status: Optional[str] = None, password: Optional[str] = None,
                      reset_2fa: bool = False) -> Dict[str, Any]:
        target = self._team_member(admin_id)
        fields: Dict[str, Any] = {}
        changes = []
        if role is not None:
            if role not in TEAM_ROLES:
                raise ValidationError("Role must be one of: " + ", ".join(TEAM_ROLES))
            fields["role"] = role
            changes.append(f"role={role}")
        if status is not None:
            if status not in ("active", "disabled"):
                raise ValidationError("Status must be active or disabled.")
            fields["status"] = status
            changes.append(f"status={status}")
        if password:
            self.validate_password(password, target["username"])
            fields["password_hash"] = self.hasher.hash_password(password)
            fields.update(failed_attempts=0, locked_until=None)
            changes.append("password reset")
        if reset_2fa:
            fields.update(totp_enabled=0, totp_secret=None)
            changes.append("2FA reset")
        if not fields:
            raise ValidationError("Nothing to change.")
        self.repo.update_admin(admin_id, bump_token_version=True, **fields)
        self.audit("admin_team_updated", by["id"], detail=f"{target['username']}: {', '.join(changes)}")
        return public_admin(self.repo.get_admin(admin_id))

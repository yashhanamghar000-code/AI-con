# -*- coding: utf-8 -*-
"""
JWT Token Provider.

* Access tokens: short-lived (``ACCESS_TOKEN_MINUTES``), ``typ=access``.
* Refresh tokens: long-lived (``REFRESH_TOKEN_DAYS``), ``typ=refresh``, rotated
  on every use (the used refresh ``jti`` is revoked).
* Every token carries a unique ``jti``; revocation is a denylist entry in the
  shared cache (Redis in production) that lives only as long as the token would.
* ``tv`` (token version) mirrors ``users.token_version``; bumping it (password
  reset, "log out everywhere", account deletion) invalidates refresh tokens.
"""

import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt

from admiro_backend.config.settings import settings
from admiro_backend.core.exceptions import AuthenticationError

ACCESS = "access"
REFRESH = "refresh"
RESET = "password_reset"

_DEMO_PREFIXES = ("aicon_token_", "admiro_token_")


def _get_cache():
    try:
        from scripts.cache_service import get_cache_service
    except ImportError:  # pragma: no cover - path variant
        from cache_service import get_cache_service
    return get_cache_service()


class JwtTokenProvider:
    """Cryptographic JWT generation/validation (HS256) with revocation support."""

    def __init__(self, secret_key: Optional[str] = None, algorithm: Optional[str] = None, cache=None):
        self.secret_key = secret_key or settings.JWT_SECRET
        self.algorithm = algorithm or settings.JWT_ALGORITHM
        self.issuer = settings.JWT_ISSUER
        self.expiration_days = settings.JWT_EXPIRATION_DAYS
        self._cache = cache

    @property
    def cache(self):
        if self._cache is None:
            self._cache = _get_cache()
        return self._cache

    # ------------------------------------------------------------------ encode
    def _encode(self, claims: Dict[str, Any], lifetime: timedelta, token_type: str) -> str:
        now = datetime.now(timezone.utc)
        data = dict(claims)
        data.update({
            "iat": now,
            "nbf": now,
            "exp": now + lifetime,
            "jti": uuid.uuid4().hex,
            "typ": token_type,
            "iss": self.issuer,
        })
        return jwt.encode(data, self.secret_key, algorithm=self.algorithm)

    def create_access_token(self, claims: Dict[str, Any]) -> str:
        return self._encode(claims, timedelta(minutes=settings.ACCESS_TOKEN_MINUTES), ACCESS)

    def create_refresh_token(self, claims: Dict[str, Any]) -> str:
        minimal = {k: claims[k] for k in ("sub", "role", "tv") if k in claims}
        return self._encode(minimal, timedelta(days=settings.REFRESH_TOKEN_DAYS), REFRESH)

    def create_reset_token(self, user_id: str, fingerprint: str) -> str:
        """Password-reset token bound to the current password hash fingerprint (single-use)."""
        return self._encode(
            {"sub": user_id, "fp": fingerprint},
            timedelta(minutes=settings.PASSWORD_RESET_MINUTES),
            RESET,
        )

    def create_token(self, payload: Dict[str, Any], expires_days: Optional[int] = None) -> str:
        """Backward-compatible API: issues an access token (or a custom-lifetime one)."""
        if expires_days is not None:
            return self._encode(payload, timedelta(days=expires_days), ACCESS)
        return self.create_access_token(payload)

    # ------------------------------------------------------------------ decode
    def decode_token(self, token: str, expected_type: Optional[str] = ACCESS) -> Dict[str, Any]:
        if not token or not isinstance(token, str):
            raise AuthenticationError("No token provided.")

        clean_token = token.strip()
        if clean_token.lower().startswith("bearer "):
            clean_token = clean_token[7:].strip()

        if clean_token.startswith(_DEMO_PREFIXES):
            if not settings.ALLOW_DEMO_TOKENS:
                raise AuthenticationError("Invalid authentication token.")
            return {
                "sub": "user_demo",
                "email": "demo@example.com",
                "name": "Demo Student",
                "role": "student",
                "typ": ACCESS,
                "demo": True,
                "exp": time.time() + 3600,
            }

        try:
            payload = jwt.decode(
                clean_token,
                self.secret_key,
                algorithms=[self.algorithm],
                options={"require": ["exp", "iat", "sub"]},
            )
        except jwt.ExpiredSignatureError:
            raise AuthenticationError("Authentication token has expired. Please log in again.")
        except jwt.InvalidTokenError:
            raise AuthenticationError("Invalid authentication token.")

        # Tokens minted before typed tokens existed carry no `typ`; treat as access.
        token_type = payload.get("typ", ACCESS)
        if expected_type and token_type != expected_type:
            raise AuthenticationError("Invalid authentication token type.")

        jti = payload.get("jti")
        if jti and self.is_revoked(jti):
            raise AuthenticationError("Authentication token has been revoked. Please log in again.")
        return payload

    # -------------------------------------------------------------- revocation
    def revoke(self, payload: Dict[str, Any]) -> None:
        jti = payload.get("jti")
        if not jti:
            return
        remaining = int(float(payload.get("exp", time.time())) - time.time())
        if remaining > 0:
            self.cache.set(f"auth:revoked:{jti}", 1, ttl_seconds=remaining + 5)

    def is_revoked(self, jti: str) -> bool:
        try:
            return self.cache.get(f"auth:revoked:{jti}") is not None
        except Exception:
            return False

    # ----------------------------------------------------------------- helpers
    def extract_token_from_header(self, authorization: Optional[Any] = None, token_param: Optional[Any] = None) -> Optional[str]:
        """Extract clean token string from Authorization header or param."""
        if authorization and isinstance(authorization, str):
            parts = authorization.strip().split()
            if len(parts) == 2 and parts[0].lower() == "bearer":
                return parts[1]
            elif len(parts) == 1:
                return parts[0]
        if token_param and isinstance(token_param, str):
            return token_param.strip()
        return None

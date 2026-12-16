# -*- coding: utf-8 -*-
"""
Legacy authentication helpers (backward-compatible shim).

Everything delegates to the production implementations in
``admiro_backend.services.auth`` so there is exactly one signing secret
(``settings.JWT_SECRET``, injected via env) and one password hashing scheme
(salted PBKDF2-SHA256). New code should use ``admiro_backend`` directly.
"""

from typing import Any, Dict, Optional

from fastapi import HTTPException, status

from admiro_backend.config.settings import settings
from admiro_backend.core.exceptions import AuthenticationError
from admiro_backend.services.auth.hasher import Pbkdf2PasswordHasher
from admiro_backend.services.auth.token_service import JwtTokenProvider

JWT_SECRET = settings.JWT_SECRET
JWT_ALGORITHM = settings.JWT_ALGORITHM
JWT_EXPIRATION_DAYS = settings.JWT_EXPIRATION_DAYS

_hasher = Pbkdf2PasswordHasher()
_tokens = JwtTokenProvider()


def hash_password(password: str) -> str:
    return _hasher.hash_password(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return _hasher.verify_password(plain_password, hashed_password)


def create_access_token(user_id: str, email: str, name: str) -> str:
    return _tokens.create_access_token({"sub": user_id, "email": email.strip().lower(), "name": name.strip()})


def decode_access_token(token: str) -> Dict[str, Any]:
    """Raises HTTPException(401) on missing, invalid, expired or revoked tokens."""
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authentication token.")
    try:
        return _tokens.decode_token(token)
    except AuthenticationError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=e.message)


def extract_token_from_header(authorization: Optional[str] = None, token_param: Optional[str] = None) -> Optional[str]:
    return _tokens.extract_token_from_header(authorization, token_param)

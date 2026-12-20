# -*- coding: utf-8 -*-
"""Time-based one-time passwords (RFC 6238, the codes Google Authenticator shows). Standard library only."""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from typing import Optional
from urllib.parse import quote

PERIOD = 30
DIGITS = 6


def new_secret() -> str:
    """160-bit random secret, base32 without padding (what authenticator apps expect)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _key(secret: str) -> bytes:
    clean = secret.replace(" ", "").upper()
    return base64.b32decode(clean + "=" * (-len(clean) % 8))


def code_at(secret: str, at: Optional[float] = None) -> str:
    counter = int((time.time() if at is None else at) // PERIOD)
    digest = hmac.new(_key(secret), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** DIGITS)
    return str(number).zfill(DIGITS)


def verify(secret: str, code: str, at: Optional[float] = None, window: int = 1) -> Optional[int]:
    """Returns the matching time step (to block replays), or None. Accepts one step of clock drift."""
    code = (code or "").replace(" ", "")
    if not secret or len(code) != DIGITS or not code.isdigit():
        return None
    now = time.time() if at is None else at
    for drift in range(-window, window + 1):
        t = now + drift * PERIOD
        if hmac.compare_digest(code_at(secret, t), code):
            return int(t // PERIOD)
    return None


def provisioning_uri(secret: str, account: str, issuer: str = "Admiro Admin") -> str:
    label = quote(f"{issuer}:{account}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&algorithm=SHA1&digits={DIGITS}&period={PERIOD}"

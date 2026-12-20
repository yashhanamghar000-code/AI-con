# -*- coding: utf-8 -*-
"""
Password Hasher Implementation.

Format: ``pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>`` with a random
16-byte salt per password and OWASP-2023 iteration count (600k).

Legacy formats still verify, so existing users can log in, and are flagged by
``needs_rehash`` so the auth service upgrades them transparently on login:
  * bare hex PBKDF2 with the old global static salt (previous default)
  * bare hex unsalted SHA-256 (scripts/auth.py legacy)
"""

import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
DEFAULT_ITERATIONS = 600_000
_LEGACY_STATIC_SALT = "admiro_education_salt_2026"
_LEGACY_ITERATIONS = 100_000


class Pbkdf2PasswordHasher:
    """Salted PBKDF2-HMAC-SHA256 hashing with legacy-hash migration support."""

    def __init__(self, iterations: int = DEFAULT_ITERATIONS):
        self.iterations = iterations

    @staticmethod
    def _derive(password: str, salt: bytes, iterations: int) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)

    def hash_password(self, password: str) -> str:
        salt = secrets.token_bytes(16)
        digest = self._derive(password, salt, self.iterations)
        return f"{ALGORITHM}${self.iterations}${salt.hex()}${digest.hex()}"

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        if not hashed_password or plain_password is None:
            return False
        if hashed_password.startswith("!"):  # account without a password (e.g. Google sign-in only)
            return False

        if hashed_password.startswith(f"{ALGORITHM}$"):
            try:
                _, iterations, salt_hex, digest_hex = hashed_password.split("$", 3)
                computed = self._derive(plain_password, bytes.fromhex(salt_hex), int(iterations))
                return hmac.compare_digest(computed.hex(), digest_hex)
            except (ValueError, TypeError):
                return False

        # Legacy: PBKDF2 with a global static salt.
        legacy_pbkdf2 = self._derive(
            plain_password, _LEGACY_STATIC_SALT.encode("utf-8"), _LEGACY_ITERATIONS
        ).hex()
        if hmac.compare_digest(legacy_pbkdf2, hashed_password):
            return True

        # Legacy: unsalted SHA-256.
        legacy_sha = hashlib.sha256(plain_password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(legacy_sha, hashed_password)

    def needs_rehash(self, hashed_password: str) -> bool:
        if not hashed_password or not hashed_password.startswith(f"{ALGORITHM}$"):
            return True
        try:
            return int(hashed_password.split("$", 2)[1]) < self.iterations
        except (ValueError, IndexError):
            return True

# -*- coding: utf-8 -*-
"""
Authentication & Cryptographic Interfaces.
Adheres to Interface Segregation Principle (ISP) and Dependency Inversion Principle (DIP).
"""

from typing import Protocol, Dict, Any, Optional


class IPasswordHasher(Protocol):
    """Abstraction for password hashing and verification."""
    def hash_password(self, password: str) -> str:
        ...

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        ...

    def needs_rehash(self, hashed_password: str) -> bool:
        ...


class ITokenProvider(Protocol):
    """Abstraction for JWT access/refresh token encoding, decoding and revocation."""
    def create_access_token(self, claims: Dict[str, Any]) -> str:
        ...

    def create_refresh_token(self, claims: Dict[str, Any]) -> str:
        ...

    def create_reset_token(self, user_id: str, fingerprint: str) -> str:
        ...

    def create_token(self, payload: Dict[str, Any], expires_days: Optional[int] = None) -> str:
        ...

    def decode_token(self, token: str, expected_type: Optional[str] = "access") -> Dict[str, Any]:
        ...

    def revoke(self, payload: Dict[str, Any]) -> None:
        ...

    def extract_token_from_header(self, authorization: Optional[str] = None, token_param: Optional[str] = None) -> Optional[str]:
        ...

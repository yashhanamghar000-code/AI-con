# -*- coding: utf-8 -*-
"""
Google sign-in: checks a Google ID token on the server.

The web app (Google Identity Services button) and the mobile app (Google Sign-In) send the ID token they got
from Google. It is accepted only when:
* it is signed by one of Google's current keys (fetched from Google and cached),
* its audience is one of our OAuth client IDs (GOOGLE_WEB_CLIENT_ID / ANDROID / IOS),
* the issuer is Google, it has not expired, and Google says the email address is verified.
"""

import logging
from typing import Any, Dict, Optional

import jwt

from admiro_backend.config.settings import settings
from admiro_backend.core.exceptions import AuthenticationError, ServiceUnavailableError

logger = logging.getLogger("admiro.auth.google")

GOOGLE_CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")


class GoogleTokenVerifier:
    def __init__(self, jwks_client=None):
        self._jwks_client = jwks_client

    @property
    def jwks_client(self):
        if self._jwks_client is None:
            self._jwks_client = jwt.PyJWKClient(GOOGLE_CERTS_URL, cache_keys=True, lifespan=6 * 3600, timeout=10)
        return self._jwks_client

    def verify(self, id_token: str) -> Dict[str, Any]:
        audiences = settings.google_client_ids
        if not audiences:
            raise ServiceUnavailableError("Google sign-in is not set up on this server yet.", code="google_not_configured")
        if not id_token or not isinstance(id_token, str) or id_token.count(".") != 2:
            raise AuthenticationError("Google sign-in failed. Please try again.")
        try:
            key = self.jwks_client.get_signing_key_from_jwt(id_token).key
        except jwt.PyJWKClientConnectionError as e:
            logger.warning("Could not fetch Google signing keys: %s", e)
            raise ServiceUnavailableError("Could not reach Google. Please try again in a minute.", code="google_unreachable")
        except (jwt.PyJWKClientError, jwt.InvalidTokenError) as e:  # unknown key or a malformed token
            logger.info("Google token rejected before signature check: %s", e)
            raise AuthenticationError("Google sign-in failed. Please try again.")
        try:
            claims = jwt.decode(id_token, key, algorithms=["RS256"], audience=audiences,
                                options={"require": ["exp", "iat", "iss", "aud", "sub"]})
        except jwt.ExpiredSignatureError:
            raise AuthenticationError("Your Google sign-in expired. Please try again.")
        except jwt.InvalidTokenError as e:
            logger.info("Rejected Google token: %s", e)
            raise AuthenticationError("Google sign-in failed. Please try again.")
        if claims.get("iss") not in GOOGLE_ISSUERS:
            raise AuthenticationError("Google sign-in failed. Please try again.")
        email = (claims.get("email") or "").strip().lower()
        if not email or claims.get("email_verified") not in (True, "true"):
            raise AuthenticationError("Your Google account's email address is not verified.")
        return {"sub": str(claims["sub"]), "email": email,
                "name": (claims.get("name") or claims.get("given_name") or email.split("@")[0]).strip()[:120],
                "picture": claims.get("picture")}


def unusable_password_hash() -> str:
    """Stored for Google-only accounts: matches no password (the hasher never produces a '!' value)."""
    import secrets
    return "!google$" + secrets.token_hex(16)


def verify_google(id_token: str, verifier: Optional[GoogleTokenVerifier] = None) -> Dict[str, Any]:
    return (verifier or GoogleTokenVerifier()).verify(id_token)

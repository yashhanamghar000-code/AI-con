# -*- coding: utf-8 -*-
"""
Configuration and Environment Settings for Admiro Backend.

All runtime configuration comes from environment variables (optionally loaded
from a local `.env` file). There are no hardcoded secrets:

* Fail closed: `ENVIRONMENT` defaults to `production`, and any value other than
  `development`/`test` (e.g. a typo like `prod`) gets the strict production
  behaviour. Debug conveniences (demo tokens, open docs, LAN CORS, reset tokens
  in API responses) exist only when development/test is chosen explicitly.
* In strict environments, a missing or weak `JWT_SECRET` aborts startup.
* In `development`/`test`, a random secret is generated once and persisted to
  `.secrets/dev_jwt_secret` (gitignored) so tokens survive restarts and are
  shared by all local workers.
"""

import logging
import os
import re
import secrets
from pathlib import Path
from typing import List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent.parent
SCRIPTS_DIR = BASE_DIR / "scripts"
FRONTEND_DIR = BASE_DIR / "admiro-web" / "dist"
CUTOFFS_DIR = BASE_DIR / "cutoffs"
VECTOR_INDEX_DIR = BASE_DIR / "vector_index" / "chroma_index"
DEFAULT_SQLITE_PATH = BASE_DIR / "admiro_app.db"
DEV_SECRET_FILE = BASE_DIR / ".secrets" / "dev_jwt_secret"

_log = logging.getLogger("admiro.settings")

STRICT_ENVIRONMENTS = {"production", "staging"}  # documented values; anything not relaxed is strict
RELAXED_ENVIRONMENTS = {"development", "test"}


def is_strict_environment(environment: str) -> bool:
    return (environment or "").strip().lower() not in RELAXED_ENVIRONMENTS


def _load_dotenv(path: Path) -> None:
    """Minimal `.env` loader (KEY=VALUE lines). Real env vars always win."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if value[:1] in ("'", '"') and value.count(value[0]) >= 2:  # quoted: keep everything inside the quotes
            value = value[1:value.index(value[0], 1)]
        else:  # unquoted: drop an inline " # comment"
            value = "" if value.startswith("#") else re.split(r"\s+#", value, maxsplit=1)[0].strip()
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / os.environ.get("ENV_FILE", ".env"))


def _env(name: str, default: Optional[str] = None) -> Optional[str]:
    val = os.environ.get(name)
    return val if val not in (None, "") else default


def _env_bool(name: str, default: bool) -> bool:
    val = _env(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    val = _env(name)
    try:
        return int(val) if val is not None else default
    except ValueError:
        return default


def _env_list(name: str, default: List[str]) -> List[str]:
    val = _env(name)
    if val is None:
        return list(default)
    return [item.strip() for item in val.split(",") if item.strip()]


def _resolve_jwt_secret(environment: str) -> str:
    secret = _env("JWT_SECRET")
    if secret:
        if is_strict_environment(environment) and len(secret) < 32:
            raise RuntimeError("JWT_SECRET must be at least 32 characters in production/staging.")
        return secret

    if is_strict_environment(environment):
        raise RuntimeError(
            "JWT_SECRET is not set. Refusing to start in a production-like environment "
            "without an injected signing secret (see .env.example)."
        )

    # Development / test: generate once, persist locally (gitignored).
    try:
        if DEV_SECRET_FILE.is_file():
            existing = DEV_SECRET_FILE.read_text(encoding="utf-8").strip()
            if existing:
                return existing
        DEV_SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
        generated = secrets.token_hex(32)
        DEV_SECRET_FILE.write_text(generated, encoding="utf-8")
        _log.warning("JWT_SECRET not set; generated a local development secret at %s", DEV_SECRET_FILE)
        return generated
    except OSError:
        _log.warning("JWT_SECRET not set and secret file not writable; using an ephemeral secret.")
        return secrets.token_hex(32)


DEFAULT_DEV_CORS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8081",
    "http://127.0.0.1:8081",
    "http://localhost:19006",
    "http://127.0.0.1:19006",
]
DEV_CORS_REGEX = r"^https?://(localhost|127\.0\.0\.1|0\.0\.0\.0|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$"


class Settings:
    """Application settings and runtime environment parameters."""

    def __init__(self) -> None:
        self.APP_NAME: str = "Admiro College & Career Foundation"
        self.APP_VERSION: str = _env("APP_VERSION", "2.3.0")
        self.ENVIRONMENT: str = (_env("ENVIRONMENT", "production") or "production").strip().lower()

        # --- Security & tokens -------------------------------------------------
        self.JWT_SECRET: str = _resolve_jwt_secret(self.ENVIRONMENT)
        self.JWT_ALGORITHM: str = "HS256"
        self.JWT_ISSUER: str = _env("JWT_ISSUER", "admiro-api")
        self.ACCESS_TOKEN_MINUTES: int = _env_int("ACCESS_TOKEN_MINUTES", 30)
        self.REFRESH_TOKEN_DAYS: int = _env_int("REFRESH_TOKEN_DAYS", 14)
        self.PASSWORD_RESET_MINUTES: int = _env_int("PASSWORD_RESET_MINUTES", 30)
        # Legacy alias kept for older callers; access tokens are now minute-based.
        self.JWT_EXPIRATION_DAYS: int = _env_int("JWT_EXPIRATION_DAYS", 7)
        # `admiro_token_*` demo tokens: never accepted in production.
        self.ALLOW_DEMO_TOKENS: bool = _env_bool(
            "ALLOW_DEMO_TOKENS", not self.is_production
        ) and not self.is_production
        self.PASSWORD_MIN_LENGTH: int = _env_int("PASSWORD_MIN_LENGTH", 8)
        # Admin access comes ONLY from the admin login set in this server's environment (ADMIN_EMAIL +
        # ADMIN_PASSWORD or ADMIN_PASSWORD_HASH), used at /admin. Student accounts never become admins:
        # the old ``admin`` user role, ADMIN_USER_IDS and ADMIN_EMAILS grant nothing any more.
        self.ADMIN_USER_IDS: List[str] = _env_list("ADMIN_USER_IDS", [])
        self.ADMIN_EMAILS: List[str] = [e.lower() for e in _env_list("ADMIN_EMAILS", [])]
        if self.ADMIN_USER_IDS or self.ADMIN_EMAILS:
            _log.error("ADMIN_USER_IDS / ADMIN_EMAILS are ignored: student accounts cannot be admins. "
                       "Set ADMIN_EMAIL and ADMIN_PASSWORD (or ADMIN_PASSWORD_HASH) and log in at /admin.")

        # --- Admin panel (/admin) --------------------------------------------
        # The only administrator login. Never hardcoded: without ADMIN_EMAIL and a password nobody can log
        # in as admin. ADMIN_PASSWORD_HASH (from `python scripts/manage_admins.py hash`) is preferred over
        # a plain ADMIN_PASSWORD; either is re-applied at every start, so the environment is the source of truth.
        # ADMIN_SUPER_USERNAME / ADMIN_SUPER_PASSWORD_HASH are older names for the same settings.
        self.ADMIN_EMAIL: str = (_env("ADMIN_EMAIL") or _env("ADMIN_SUPER_USERNAME") or "").strip().lower()
        self.ADMIN_PASSWORD: str = _env("ADMIN_PASSWORD", "") or ""
        self.ADMIN_PASSWORD_HASH: str = (_env("ADMIN_PASSWORD_HASH") or _env("ADMIN_SUPER_PASSWORD_HASH") or "").strip()
        # Recovery: start once with ADMIN_RESET_2FA=true to clear the admin's two-step login, then remove it.
        self.ADMIN_RESET_2FA: bool = _env_bool("ADMIN_RESET_2FA", _env_bool("ADMIN_SUPER_RESET", False))
        self.ADMIN_REQUIRE_2FA: bool = _env_bool("ADMIN_REQUIRE_2FA", self.ENVIRONMENT != "test")
        # Extra admin logins (support / content / viewer) made in the panel. Off: only ADMIN_EMAIL can log in.
        self.ADMIN_TEAM_ENABLED: bool = _env_bool("ADMIN_TEAM_ENABLED", False)
        self.ADMIN_SESSION_MINUTES: int = _env_int("ADMIN_SESSION_MINUTES", 120)
        self.ADMIN_MAX_FAILED_LOGINS: int = _env_int("ADMIN_MAX_FAILED_LOGINS", 5)
        self.ADMIN_LOCK_MINUTES: int = _env_int("ADMIN_LOCK_MINUTES", 15)

        # --- HTTP / transport --------------------------------------------------
        # Google sign-in. Client IDs are public values from Google Cloud Console (OAuth client IDs).
        # The web ID is sent to the web app through /api/config; Android/iOS IDs are only checked here.
        self.GOOGLE_WEB_CLIENT_ID: str = _env("GOOGLE_WEB_CLIENT_ID", "") or ""
        self.GOOGLE_ANDROID_CLIENT_ID: str = _env("GOOGLE_ANDROID_CLIENT_ID", "") or ""
        self.GOOGLE_IOS_CLIENT_ID: str = _env("GOOGLE_IOS_CLIENT_ID", "") or ""

        self.CORS_ORIGINS: List[str] = _env_list(
            "CORS_ORIGINS", [] if self.is_production else DEFAULT_DEV_CORS
        )
        self.CORS_ORIGIN_REGEX: Optional[str] = _env(
            "CORS_ORIGIN_REGEX", None if self.is_production else DEV_CORS_REGEX
        )
        self.TRUSTED_HOSTS: List[str] = _env_list("TRUSTED_HOSTS", ["*"])
        self.MAX_REQUEST_BYTES: int = _env_int("MAX_REQUEST_BYTES", 1_000_000)
        self.ENABLE_HSTS: bool = _env_bool("ENABLE_HSTS", self.is_production)
        self.DOCS_ENABLED: bool = _env_bool("DOCS_ENABLED", not self.is_production)
        self.PUBLIC_APP_URL: str = (_env("PUBLIC_APP_URL", "http://localhost:8000") or "").rstrip("/")

        # --- Rate limiting -----------------------------------------------------
        self.RATE_LIMIT_ENABLED: bool = _env_bool("RATE_LIMIT_ENABLED", self.ENVIRONMENT != "test")
        self.RATE_LIMIT_AUTH_PER_MIN: int = _env_int("RATE_LIMIT_AUTH_PER_MIN", 10)
        self.RATE_LIMIT_CHAT_PER_MIN: int = _env_int("RATE_LIMIT_CHAT_PER_MIN", 20)
        self.RATE_LIMIT_PDF_PER_MIN: int = _env_int("RATE_LIMIT_PDF_PER_MIN", 10)
        self.RATE_LIMIT_DEFAULT_PER_MIN: int = _env_int("RATE_LIMIT_DEFAULT_PER_MIN", 120)
        self.TRUST_PROXY_HEADERS: bool = _env_bool("TRUST_PROXY_HEADERS", False)
        # Number of reverse proxies you operate in front of the app (nginx = 1; CDN -> LB -> nginx = 3).
        self.TRUSTED_PROXY_HOPS: int = max(1, _env_int("TRUSTED_PROXY_HOPS", 1))

        # --- Chat / AI ---------------------------------------------------------
        self.CHAT_TIMEOUT_SECONDS: int = _env_int("CHAT_TIMEOUT_SECONDS", 60)
        self.CHAT_MAX_QUERY_CHARS: int = _env_int("CHAT_MAX_QUERY_CHARS", 2000)
        self.REPORT_TTL_SECONDS: int = _env_int("REPORT_TTL_SECONDS", 86400)
        self.OLLAMA_URL: str = _env("OLLAMA_URL", "http://localhost:11434") or ""
        self.SUPPORTED_LANGUAGES: List[str] = ["en", "mr", "hi"]

        # --- Uploads (PDF grounding, voice) --------------------------------------
        # The global MAX_REQUEST_BYTES (1 MB) stays the default; only these multipart routes get more.
        self.PDF_UPLOAD_MAX_BYTES: int = _env_int("PDF_UPLOAD_MAX_BYTES", 10 * 1024 * 1024)
        self.PDF_MAX_PAGES: int = _env_int("PDF_MAX_PAGES", 60)
        self.PDF_MAX_DOCS_PER_USER: int = _env_int("PDF_MAX_DOCS_PER_USER", 10)
        self.AUDIO_UPLOAD_MAX_BYTES: int = _env_int("AUDIO_UPLOAD_MAX_BYTES", 8 * 1024 * 1024)
        # Server-side speech-to-text fallback (used when the device has no speech recogniser).
        # "faster_whisper" needs `pip install faster-whisper`; "none" disables the endpoint (503).
        self.STT_PROVIDER: str = (_env("STT_PROVIDER", "faster_whisper") or "none").lower()
        self.WHISPER_MODEL: str = _env("WHISPER_MODEL", "small") or "small"
        # Load the Whisper model during startup warm-up instead of on the first voice question.
        self.WHISPER_PRELOAD: bool = _env_bool("WHISPER_PRELOAD", False)
        # OCR for scanned PDFs / photos of documents: "tesseract" (needs the tesseract binary with
        # eng+mar+hin language data) or "none". Missing binary -> scanned files are rejected with a clear message.
        self.OCR_PROVIDER: str = (_env("OCR_PROVIDER", "tesseract") or "none").lower()
        self.OCR_MAX_PAGES: int = _env_int("OCR_MAX_PAGES", 5)

        # --- Performance -----------------------------------------------------------
        # Build the chat pipeline and run one representative query in the background at startup,
        # so the first student does not wait for model/data loading. Off in tests.
        self.WARM_ON_STARTUP: bool = _env_bool("WARM_ON_STARTUP", self.ENVIRONMENT != "test")
        # Per-user answer cache for repeated questions (same question, language and profile).
        self.CHAT_CACHE_TTL_SECONDS: int = _env_int("CHAT_CACHE_TTL_SECONDS", 900)
        # Requests slower than this are logged as WARNING "slow_request" and counted in /api/admin/performance.
        self.SLOW_REQUEST_SECONDS: float = float(_env("SLOW_REQUEST_SECONDS", "3") or 3)

        # --- Alerts (CAP round reminders, push to the mobile app via the Expo push service) ---
        self.PUSH_ENABLED: bool = _env_bool("PUSH_ENABLED", False)
        self.ALERTS_ENABLED: bool = _env_bool("ALERTS_ENABLED", self.ENVIRONMENT != "test")
        self.ALERTS_INTERVAL_HOURS: int = _env_int("ALERTS_INTERVAL_HOURS", 6)

        # --- Growth: referrals, family (parent) view ---
        self.REFERRAL_REWARD_DAYS: int = _env_int("REFERRAL_REWARD_DAYS", 15)
        self.FAMILY_INVITE_HOURS: int = _env_int("FAMILY_INVITE_HOURS", 72)

        # --- WhatsApp bot (Meta WhatsApp Cloud API); off unless all three are set ---
        self.WHATSAPP_VERIFY_TOKEN: str = _env("WHATSAPP_VERIFY_TOKEN", "") or ""
        self.WHATSAPP_ACCESS_TOKEN: str = _env("WHATSAPP_ACCESS_TOKEN", "") or ""
        self.WHATSAPP_APP_SECRET: str = _env("WHATSAPP_APP_SECRET", "") or ""
        self.WHATSAPP_PHONE_NUMBER_ID: str = _env("WHATSAPP_PHONE_NUMBER_ID", "") or ""
        self.WHATSAPP_DISPLAY_NUMBER: str = _env("WHATSAPP_DISPLAY_NUMBER", "") or ""  # shown in the app, e.g. +91 98xxxxxx
        self.WHATSAPP_GRAPH_VERSION: str = _env("WHATSAPP_GRAPH_VERSION", "v21.0") or "v21.0"

        # --- Subscriptions / payments --------------------------------------------
        # Every product endpoint needs an authenticated user with an active subscription (402 otherwise).
        self.SUBSCRIPTION_REQUIRED: bool = _env_bool("SUBSCRIPTION_REQUIRED", True)
        # "mock" (instant activation, refused in production) | "razorpay" (signature-verified checkout).
        self.PAYMENT_PROVIDER: str = (_env("PAYMENT_PROVIDER", "razorpay" if self.is_production else "mock")
                                      or "mock").lower()
        self.RAZORPAY_KEY_ID: Optional[str] = _env("RAZORPAY_KEY_ID")
        self.RAZORPAY_KEY_SECRET: Optional[str] = _env("RAZORPAY_KEY_SECRET")

        # --- Data stores -------------------------------------------------------
        self.DATABASE_URL: Optional[str] = _env("DATABASE_URL") or _env("POSTGRES_URL")
        self.DB_POOL_MIN: int = _env_int("DB_POOL_MIN", 1)
        self.DB_POOL_MAX: int = _env_int("DB_POOL_MAX", 10)
        self.SQLITE_PATH: Path = Path(_env("SQLITE_PATH", str(DEFAULT_SQLITE_PATH)))
        self.REDIS_URL: Optional[str] = _env("REDIS_URL")

        # --- Observability -----------------------------------------------------
        self.LOG_LEVEL: str = (_env("LOG_LEVEL", "INFO") or "INFO").upper()
        self.LOG_FORMAT: str = (_env("LOG_FORMAT", "json" if self.is_production else "text") or "text").lower()
        self.SENTRY_DSN: Optional[str] = _env("SENTRY_DSN")
        self.SENTRY_TRACES_SAMPLE_RATE: float = float(_env("SENTRY_TRACES_SAMPLE_RATE", "0.1") or 0.1)
        self.METRICS_ENABLED: bool = _env_bool("METRICS_ENABLED", True)
        self.METRICS_TOKEN: Optional[str] = _env("METRICS_TOKEN")

        # --- Notifications (email) ----------------------------------------------
        self.SMTP_HOST: Optional[str] = _env("SMTP_HOST")
        self.SMTP_PORT: int = _env_int("SMTP_PORT", 587)
        self.SMTP_USER: Optional[str] = _env("SMTP_USER")
        self.SMTP_PASSWORD: Optional[str] = _env("SMTP_PASSWORD")
        self.SMTP_USE_TLS: bool = _env_bool("SMTP_USE_TLS", True)
        self.EMAIL_FROM: str = _env("EMAIL_FROM", "Admiro <no-reply@admiro.live>") or ""

        # --- Paths ---------------------------------------------------------------
        self.ROOT_PATH: Path = BASE_DIR
        self.FRONTEND_PATH: Path = FRONTEND_DIR
        self.CUTOFFS_PATH: Path = CUTOFFS_DIR
        self.VECTOR_INDEX_PATH: Path = VECTOR_INDEX_DIR

    @property
    def google_client_ids(self) -> List[str]:
        return [c for c in (self.GOOGLE_WEB_CLIENT_ID, self.GOOGLE_ANDROID_CLIENT_ID, self.GOOGLE_IOS_CLIENT_ID) if c]

    @property
    def is_production(self) -> bool:
        return is_strict_environment(getattr(self, "ENVIRONMENT", "production"))


settings = Settings()

# -*- coding: utf-8 -*-
"""
Pure-ASGI middleware (streaming/SSE safe):

* ``RequestContextMiddleware`` – request IDs, access logs, Prometheus metrics.
* ``ApiVersionMiddleware``     – serves every ``/api/*`` route under ``/api/v1/*``.
* ``SecurityHeadersMiddleware``– HSTS, CSP, nosniff, frame-deny, referrer policy.
* ``BodySizeLimitMiddleware``  – rejects request bodies above ``MAX_REQUEST_BYTES``.
* ``RateLimitMiddleware``      – fixed-window limits per user (JWT ``sub``) or IP,
  stored in the shared cache (Redis in production) so limits hold across workers.
"""

import json
import logging
import re
import time
import uuid
from typing import Callable, Iterable, List, Optional, Tuple

from admiro_backend.config.settings import settings
from admiro_backend.core import metrics
from admiro_backend.core.logging_config import request_id_var, user_id_var

logger = logging.getLogger("admiro.http")
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def _header(scope, name: bytes) -> Optional[str]:
    for k, v in scope.get("headers") or []:
        if k == name:
            return v.decode("latin-1")
    return None


def client_ip(scope) -> str:
    if settings.TRUST_PROXY_HEADERS:
        fwd = _header(scope, b"x-forwarded-for")
        if fwd:
            # Proxies *append* to X-Forwarded-For, so everything left of the entries our own proxies added
            # is client-controlled. Count TRUSTED_PROXY_HOPS from the right; never trust the leftmost value
            # (that would let anyone rotate a fake IP per request and bypass rate limits).
            hops = [h.strip() for h in fwd.split(",") if h.strip()]
            if hops:
                return hops[-min(settings.TRUSTED_PROXY_HOPS, len(hops))]
        real = _header(scope, b"x-real-ip")
        if real:
            return real.strip()
    client = scope.get("client")
    return client[0] if client else "unknown"


async def _send_json(send, status: int, body: dict, headers: Iterable[Tuple[bytes, bytes]] = ()) -> None:
    raw = json.dumps(body).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(raw)).encode())] + list(headers),
    })
    await send({"type": "http.response.body", "body": raw})


class RequestContextMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        incoming = _header(scope, b"x-request-id")
        rid = incoming if incoming and _REQUEST_ID_RE.match(incoming) else uuid.uuid4().hex
        # Each ASGI request runs in its own task context, so these never leak across requests.
        request_id_var.set(rid)
        user_id_var.set("-")
        scope.setdefault("state", {})["request_id"] = rid
        start = time.perf_counter()
        status_holder = {"code": 500}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status_holder["code"] = message["status"]
                headers = list(message.get("headers") or [])
                headers.append((b"x-request-id", rid.encode()))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration = time.perf_counter() - start
            route = scope.get("route")
            route_path = getattr(route, "path", None) or ("static" if not scope["path"].startswith("/api") else "unmatched")
            labels = {"method": scope["method"], "route": route_path, "status": str(status_holder["code"])}
            metrics.inc("admiro_http_requests_total", labels)
            metrics.observe("admiro_http_request_duration_seconds", duration,
                            {"method": scope["method"], "route": route_path})
            if route_path.startswith("/api") and route_path != "/api/health":
                key = f'{scope["method"]} {route_path}'
                if metrics.record_latency(key, duration, settings.SLOW_REQUEST_SECONDS):
                    logger.warning("slow_request %s %.0fms (threshold %.0fms)", key, duration * 1000,
                                   settings.SLOW_REQUEST_SECONDS * 1000,
                                   extra={"route": route_path, "duration_ms": round(duration * 1000, 1),
                                          "alert": "slow_request"})
            if scope["path"] not in ("/api/health", "/metrics"):
                logger.info(
                    "%s %s %s %.1fms", scope["method"], scope["path"], status_holder["code"], duration * 1000,
                    extra={"http_method": scope["method"], "path": scope["path"], "route": route_path,
                           "status": status_holder["code"], "duration_ms": round(duration * 1000, 1),
                           "client_ip": client_ip(scope)},
                )


class ApiVersionMiddleware:
    """Rewrite ``/api/v1/...`` to the canonical ``/api/...`` handlers."""

    PREFIX = "/api/v1/"

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            path = scope.get("path", "")
            if path.startswith(self.PREFIX) or path == "/api/v1":
                scope = dict(scope)
                new_path = "/api/" + path[len(self.PREFIX):]
                scope["path"] = new_path.rstrip("/") if path == "/api/v1" else new_path
                scope["raw_path"] = scope["path"].encode()
                scope["api_version"] = "v1"
        await self.app(scope, receive, send)


# Razorpay Checkout (subscription paywall) loads checkout.js, opens its payment frame and calls its APIs.
# media-src blob: lets the voice recorder preview/encode clips locally.
# accounts.google.com/gsi/ is Google's sign-in button (script, its iframe, its styles and its status calls).
DEFAULT_CSP = (
    "default-src 'self'; "
    "script-src 'self' https://checkout.razorpay.com https://accounts.google.com/gsi/client; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://accounts.google.com/gsi/style; "
    "font-src 'self' https://fonts.gstatic.com data:; "
    "img-src 'self' data: blob: https:; "
    "media-src 'self' blob:; "
    "connect-src 'self' https://api.razorpay.com https://lumberjack.razorpay.com https://accounts.google.com/gsi/; "
    "frame-src https://api.razorpay.com https://checkout.razorpay.com https://accounts.google.com/gsi/; "
    "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'"
)


class SecurityHeadersMiddleware:
    def __init__(self, app, csp: str = DEFAULT_CSP, hsts: bool = False):
        self.app = app
        self.csp = csp
        self.hsts = hsts

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        is_docs = path.startswith(("/docs", "/redoc", "/openapi.json"))

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                existing = {k.lower() for k, _ in headers}
                add = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    # Microphone stays available to our own origin for voice questions (Web Speech API).
                    (b"permissions-policy", b"camera=(), microphone=(self), geolocation=()"),
                    # allow-popups: Google sign-in may open its account chooser in a popup.
                    (b"cross-origin-opener-policy", b"same-origin-allow-popups"),
                ]
                if not is_docs:
                    add.append((b"content-security-policy", self.csp.encode()))
                if self.hsts:
                    add.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
                if path.startswith("/api/"):
                    add.append((b"cache-control", b"no-store"))
                headers.extend((k, v) for k, v in add if k not in existing)
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


class _BodyTooLarge(Exception):
    pass


class BodySizeLimitMiddleware:
    """Global request-body cap with optional larger per-path budgets (e.g. PDF uploads).

    Runs after ``ApiVersionMiddleware``, so ``/api/v1/...`` paths are already canonical here.
    """

    def __init__(self, app, max_bytes: int, path_limits: Optional[dict] = None):
        self.app = app
        self.max_bytes = max_bytes
        self.path_limits = dict(path_limits or {})

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        limit = self.path_limits.get(scope.get("path", "").rstrip("/"), self.max_bytes)
        declared = _header(scope, b"content-length")
        if declared and declared.isdigit() and int(declared) > limit:
            return await _send_json(send, 413, {
                "success": False, "detail": "Request body too large.",
                "error": {"code": "payload_too_large", "message": "Request body too large."},
            })

        received = 0
        response_started = False

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise _BodyTooLarge()
            return message

        async def tracking_send(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _BodyTooLarge:
            if not response_started:
                await _send_json(send, 413, {
                    "success": False, "detail": "Request body too large.",
                    "error": {"code": "payload_too_large", "message": "Request body too large."},
                })


class RateLimitRule:
    def __init__(self, name: str, match: Callable[[str, str], bool], limit_getter: Callable[[], int],
                 window_seconds: int = 60):
        self.name = name
        self.match = match
        self.limit_getter = limit_getter
        self.window = window_seconds


def default_rules() -> List[RateLimitRule]:
    return [
        RateLimitRule("admin_auth", lambda m, p: p.startswith("/api/admin/panel/auth/") and m == "POST",
                      lambda: settings.RATE_LIMIT_AUTH_PER_MIN),
        RateLimitRule("auth", lambda m, p: p.startswith("/api/auth/") and m == "POST",
                      lambda: settings.RATE_LIMIT_AUTH_PER_MIN),
        RateLimitRule("chat", lambda m, p: p.startswith("/api/chat") and m == "POST",
                      lambda: settings.RATE_LIMIT_CHAT_PER_MIN),
        RateLimitRule("pdf", lambda m, p: p.startswith(("/api/chat/pdf/", "/api/reports/", "/api/documents/check")),
                      lambda: settings.RATE_LIMIT_PDF_PER_MIN),
        RateLimitRule("api", lambda m, p: p.startswith("/api/") and p != "/api/health",
                      lambda: settings.RATE_LIMIT_DEFAULT_PER_MIN),
    ]


class RateLimitMiddleware:
    """First matching rule wins. Identity = authenticated user id, else client IP."""

    def __init__(self, app, cache_getter: Callable, token_decoder: Callable[[str], Optional[str]],
                 rules: Optional[List[RateLimitRule]] = None):
        self.app = app
        self.cache_getter = cache_getter
        self.token_decoder = token_decoder
        self.rules = rules or default_rules()

    def _identity(self, scope) -> str:
        auth = _header(scope, b"authorization")
        if auth and auth.lower().startswith("bearer "):
            uid = self.token_decoder(auth[7:].strip())
            if uid:
                return f"user:{uid}"
        return f"ip:{client_ip(scope)}"

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not settings.RATE_LIMIT_ENABLED or scope.get("method") == "OPTIONS":
            return await self.app(scope, receive, send)

        method, path = scope["method"], scope["path"]
        rule = next((r for r in self.rules if r.match(method, path)), None)
        if rule is None:
            return await self.app(scope, receive, send)

        limit = rule.limit_getter()
        window_start = int(time.time()) // rule.window * rule.window
        reset_in = window_start + rule.window - int(time.time())
        key = f"rl:{rule.name}:{self._identity(scope)}:{window_start}"
        try:
            count = self.cache_getter().incr(key, rule.window + 1)
        except Exception as e:  # never take the API down because the limiter store is unavailable
            logger.warning("Rate limiter store error: %s", e)
            return await self.app(scope, receive, send)

        remaining = max(0, limit - count)
        rl_headers = [
            (b"x-ratelimit-limit", str(limit).encode()),
            (b"x-ratelimit-remaining", str(remaining).encode()),
            (b"x-ratelimit-reset", str(reset_in).encode()),
        ]
        if count > limit:
            metrics.inc("admiro_rate_limited_total", {"rule": rule.name})
            logger.warning("Rate limit exceeded", extra={"rule": rule.name, "path": path})
            return await _send_json(send, 429, {
                "success": False,
                "detail": "Too many requests. Please slow down and try again shortly.",
                "error": {"code": "rate_limited", "message": "Too many requests.",
                          "request_id": request_id_var.get()},
            }, headers=rl_headers + [(b"retry-after", str(reset_in).encode())])

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                message["headers"] = list(message.get("headers") or []) + rl_headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


class AppControlMiddleware:
    """Admin-panel switches, enforced on the server so they also hold for old app versions.

    * Maintenance mode: every ``/api`` request answers 503 ``maintenance`` except health checks, ``/api/config``,
      the admin panel, login/refresh, and requests from staff (admin / counsellor) tokens.
    * Feature switches: a switched-off feature answers 403 ``feature_disabled``. The ``X-Admiro-Client: web|app``
      header says which app is asking; without it a feature is blocked only when it is off in both.
    """

    OPEN_DURING_MAINTENANCE_AUTH = ("/api/auth/login", "/api/auth/refresh")

    def __init__(self, app, config_getter: Callable, role_decoder: Callable[[str], Optional[str]]):
        self.app = app
        self.config_getter = config_getter
        self.role_decoder = role_decoder

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") == "OPTIONS" or not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, send)
        from admiro_backend.services.admin.app_config import (
            DISABLED_MESSAGE, MAINTENANCE_OPEN, pick_language,
        )
        path, method = scope["path"], scope["method"]
        try:
            config = self.config_getter()
            maintenance = config.maintenance()
        except Exception as e:  # never take the API down because settings could not be read
            logger.warning("App control unavailable: %s", e)
            return await self.app(scope, receive, send)
        lang = pick_language(_header(scope, b"accept-language"))

        if maintenance["enabled"] and not path.startswith(MAINTENANCE_OPEN) \
                and path not in self.OPEN_DURING_MAINTENANCE_AUTH and not self._is_staff(scope):
            message = maintenance["message"].get(lang) or maintenance["message"]["en"]
            return await _send_json(send, 503, {
                "success": False, "detail": message,
                "error": {"code": "maintenance", "message": message, "messages": maintenance["message"],
                          "request_id": request_id_var.get()},
            }, headers=[(b"retry-after", b"300")])

        feature = config.feature_for_path(method, path)
        if feature:
            platform = (_header(scope, b"x-admiro-client") or "").strip().lower() or None
            if not config.feature_enabled(feature, platform):
                message = DISABLED_MESSAGE[lang]
                return await _send_json(send, 403, {
                    "success": False, "detail": message,
                    "error": {"code": "feature_disabled", "feature": feature, "message": message,
                              "messages": DISABLED_MESSAGE, "request_id": request_id_var.get()},
                })
        return await self.app(scope, receive, send)

    def _is_staff(self, scope) -> bool:
        auth = _header(scope, b"authorization") or ""
        parts = auth.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return False
        try:
            return self.role_decoder(parts[1]) in ("admin", "counselor")
        except Exception:
            return False

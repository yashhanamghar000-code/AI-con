# -*- coding: utf-8 -*-
"""
App controls the super admin changes at run time: feature switches, maintenance mode ("stop app"),
minimum app version and announcements.

Values live in the ``app_settings`` table and are cached in each worker for a few seconds, so a change
reaches every server process within ``CACHE_SECONDS``. The API enforces switches (``AppControlMiddleware``);
the web and mobile apps read ``GET /api/config`` to hide switched-off features and show notices.
"""

import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from admiro_backend.services.admin.admin_repository import AdminRepository, utcnow

CACHE_SECONDS = 5
PLATFORMS = ("web", "app")

# key -> (label, API paths it guards as (method or "*", path prefix))
FEATURES: Dict[str, Tuple[str, List[Tuple[str, str]]]] = {
    "signups": ("New sign-ups", [("POST", "/api/auth/register")]),
    "google_login": ("Google login", [("POST", "/api/auth/google")]),
    "chat": ("AI chat", [("POST", "/api/chat"), ("POST", "/api/chat/stream")]),
    "voice": ("Voice input", [("*", "/api/chat/transcribe"), ("*", "/api/chat/voice")]),
    "pdf_upload": ("PDF upload in chat", [("*", "/api/chat/upload-pdf")]),
    "simulator": ("CAP round simulator", [("*", "/api/admission/simulate")]),
    "cost_calculator": ("4-year cost calculator", [("*", "/api/admission/costs")]),
    "allotment_advisor": ("Allotment advisor (freeze / float / slide)", [("*", "/api/admission/allotment")]),
    "option_form": ("Option form builder", [("*", "/api/admission/option-form")]),
    "colleges": ("College search and compare", [("*", "/api/colleges")]),
    "journey": ("Admission journey and dates", [("*", "/api/journey")]),
    "family": ("Parent / family view", [("*", "/api/family")]),
    "referrals": ("Referrals", [("*", "/api/referrals")]),
    "whatsapp": ("WhatsApp bot", [("*", "/api/whatsapp")]),
}

# Requests that always pass maintenance mode: health checks, the config the apps poll, the admin panel.
MAINTENANCE_OPEN = ("/api/health", "/api/ready", "/api/config", "/api/admin/panel")

DEFAULT_MAINTENANCE = {
    "enabled": False,
    "message": {
        "en": "Admiro is down for maintenance. Please check back soon.",
        "mr": "Admiro सध्या देखभालीसाठी बंद आहे. कृपया थोड्या वेळाने पुन्हा पाहा.",
        "hi": "Admiro अभी रखरखाव के लिए बंद है. कृपया थोड़ी देर बाद फिर देखें.",
    },
}
DISABLED_MESSAGE = {
    "en": "This feature is switched off for now. Please try again later.",
    "mr": "हे फीचर सध्या बंद आहे. कृपया नंतर पुन्हा प्रयत्न करा.",
    "hi": "यह फ़ीचर अभी बंद है. कृपया बाद में फिर कोशिश करें.",
}
DEFAULT_APP_VERSION = {"min_version": "", "latest_version": "", "store_url_android": "", "store_url_ios": ""}

LEVELS = ("info", "warning", "success")
AUDIENCES = ("all", "students", "parents", "web", "app")


def _version_tuple(v: str) -> Tuple[int, ...]:
    out = []
    for part in (v or "").strip().split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out)


def version_below(current: str, minimum: str) -> bool:
    if not minimum or not current:
        return False
    return _version_tuple(current) < _version_tuple(minimum)


def pick_language(accept_language: Optional[str]) -> str:
    for part in (accept_language or "").lower().split(","):
        code = part.split(";")[0].strip()[:2]
        if code in ("en", "mr", "hi"):
            return code
    return "en"


class AppConfigService:
    def __init__(self, db):
        self.repo = AdminRepository(db)
        self._lock = threading.Lock()
        self._cached: Optional[Dict[str, Any]] = None
        self._cached_at = 0.0

    # ----------------------------------------------------------------- reading
    def _load(self) -> Dict[str, Any]:
        with self._lock:
            if self._cached is not None and time.monotonic() - self._cached_at < CACHE_SECONDS:
                return self._cached
        try:
            stored = self.repo.all_settings()
            announcements = self.repo.list_announcements(active_only=True)
        except Exception:  # database not migrated yet: behave as if nothing was switched off
            stored, announcements = {}, []
        data = {"stored": stored, "announcements": announcements}
        with self._lock:
            self._cached, self._cached_at = data, time.monotonic()
        return data

    def invalidate(self) -> None:
        with self._lock:
            self._cached = None

    def features(self) -> Dict[str, Dict[str, bool]]:
        stored = (self._load()["stored"].get("features") or {}).get("value") or {}
        out = {}
        for key in FEATURES:
            val = stored.get(key) if isinstance(stored, dict) else None
            out[key] = {p: bool((val or {}).get(p, True)) for p in PLATFORMS}
        return out

    def feature_enabled(self, key: str, platform: Optional[str] = None) -> bool:
        flags = self.features().get(key)
        if flags is None:
            return True
        if platform in PLATFORMS:
            return flags[platform]
        return any(flags.values())  # caller did not say which app: only blocked when off everywhere

    def feature_for_path(self, method: str, path: str) -> Optional[str]:
        clean = path.rstrip("/") or "/"
        for key, (_, rules) in FEATURES.items():
            for m, prefix in rules:
                if (m == "*" or m == method) and (clean == prefix or clean.startswith(prefix + "/")):
                    # "/api/chat" guards only the ask endpoints, never /api/chat/history etc.
                    if prefix == "/api/chat" and clean != "/api/chat":
                        continue
                    return key
        return None

    def maintenance(self) -> Dict[str, Any]:
        stored = (self._load()["stored"].get("maintenance") or {}).get("value") or {}
        msg = dict(DEFAULT_MAINTENANCE["message"])
        msg.update({k: v for k, v in (stored.get("message") or {}).items() if k in msg and v})
        return {"enabled": bool(stored.get("enabled", False)), "message": msg}

    def app_version(self) -> Dict[str, str]:
        stored = (self._load()["stored"].get("app_version") or {}).get("value") or {}
        return {k: str(stored.get(k) or "") for k in DEFAULT_APP_VERSION}

    def active_announcements(self, platform: Optional[str] = None, role: Optional[str] = None) -> List[Dict[str, Any]]:
        now = utcnow()
        out = []
        for a in self._load()["announcements"]:
            if a.get("starts_at") and a["starts_at"] > now:
                continue
            if a.get("ends_at") and a["ends_at"] < now:
                continue
            aud = a.get("audience", "all")
            if aud in ("web", "app") and platform and platform != aud:
                continue
            if aud == "students" and role and role != "student":
                continue
            if aud == "parents" and role and role != "parent":
                continue
            out.append({k: a[k] for k in ("id", "title", "body", "level", "audience", "ends_at")})
        return out

    def public_config(self, platform: Optional[str] = None, role: Optional[str] = None,
                      app_version: Optional[str] = None) -> Dict[str, Any]:
        from admiro_backend.config.settings import settings
        version = self.app_version()
        flags = self.features()
        plat = platform if platform in PLATFORMS else "web"
        return {
            "success": True,
            "maintenance": self.maintenance(),
            "features": {k: v[plat] for k, v in flags.items()},
            "announcements": self.active_announcements(platform, role),
            "app_version": {**version, "update_required": version_below(app_version or "", version["min_version"])},
            "google": {"enabled": bool(settings.google_client_ids) and flags["google_login"][plat],
                       "web_client_id": settings.GOOGLE_WEB_CLIENT_ID,
                       "android_client_id": settings.GOOGLE_ANDROID_CLIENT_ID,
                       "ios_client_id": settings.GOOGLE_IOS_CLIENT_ID},
        }

    # ----------------------------------------------------------------- writing
    def set_features(self, changes: Dict[str, Dict[str, bool]], by: str) -> Dict[str, Dict[str, bool]]:
        current = self.features()
        for key, val in changes.items():
            if key not in FEATURES or not isinstance(val, dict):
                raise ValueError(f"Unknown feature: {key}")
            for p, on in val.items():
                if p not in PLATFORMS:
                    raise ValueError(f"Unknown platform: {p}")
                current[key][p] = bool(on)
        self.repo.set_setting("features", current, by)
        self.invalidate()
        return current

    def set_maintenance(self, enabled: bool, message: Optional[Dict[str, str]], by: str) -> Dict[str, Any]:
        current = self.maintenance()
        msg = current["message"]
        for k, v in (message or {}).items():
            if k in msg and isinstance(v, str) and v.strip():
                msg[k] = v.strip()[:500]
        self.repo.set_setting("maintenance", {"enabled": bool(enabled), "message": msg}, by)
        self.invalidate()
        return self.maintenance()

    def set_app_version(self, values: Dict[str, str], by: str) -> Dict[str, str]:
        current = self.app_version()
        current.update({k: str(v or "").strip()[:200] for k, v in values.items() if k in DEFAULT_APP_VERSION})
        self.repo.set_setting("app_version", current, by)
        self.invalidate()
        return current

    def create_announcement(self, title: Dict[str, str], body: Dict[str, str], level: str, audience: str,
                            starts_at: Optional[str], ends_at: Optional[str], by: str) -> Dict[str, Any]:
        if level not in LEVELS:
            raise ValueError("level must be one of " + ", ".join(LEVELS))
        if audience not in AUDIENCES:
            raise ValueError("audience must be one of " + ", ".join(AUDIENCES))
        if not (title.get("en") or "").strip() or not (body.get("en") or "").strip():
            raise ValueError("An English title and message are required (Marathi and Hindi are optional).")
        ann = {"id": f"ann_{uuid.uuid4().hex[:10]}",
               "title": {k: v.strip()[:120] for k, v in title.items() if k in ("en", "mr", "hi") and v and v.strip()},
               "body": {k: v.strip()[:1000] for k, v in body.items() if k in ("en", "mr", "hi") and v and v.strip()},
               "level": level, "audience": audience, "starts_at": starts_at or None, "ends_at": ends_at or None,
               "created_by": by, "active": True}
        self.repo.create_announcement(ann)
        self.invalidate()
        return ann

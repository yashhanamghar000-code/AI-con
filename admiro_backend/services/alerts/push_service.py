# -*- coding: utf-8 -*-
"""Push notifications to the mobile app through the Expo push service.

Delivery is off unless PUSH_ENABLED is set; tokens are still stored so turning it on later reaches
everyone who allowed notifications. Sending runs on a background thread and never blocks a request.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from admiro_backend.config.settings import settings

logger = logging.getLogger("admiro.push")

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
TOKEN_RE = re.compile(r"^(ExponentPushToken|ExpoPushToken)\[[A-Za-z0-9_\-]{10,}\]$")
BATCH = 100


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class PushService:
    def __init__(self, db, sender=None):
        self.db = db
        self._sender = sender  # injectable for tests

    @property
    def enabled(self) -> bool:
        return bool(getattr(settings, "PUSH_ENABLED", False))

    def register(self, user_id: str, token: str, platform: str, language: Optional[str] = None) -> None:
        token = (token or "").strip()
        if not TOKEN_RE.match(token):
            from admiro_backend.core.exceptions import ValidationError
            raise ValidationError("Not a valid Expo push token.")
        platform = platform if platform in ("ios", "android", "web") else "android"
        ph = self.db.ph
        self.db._execute(f"DELETE FROM push_tokens WHERE token = {ph}", (token,))
        self.db._execute(f"INSERT INTO push_tokens (token, user_id, platform, language, created_at) VALUES ({ph}, {ph}, {ph}, {ph}, {ph})",
                         (token, user_id, platform, language, _now()))

    def unregister(self, user_id: str, token: str) -> None:
        ph = self.db.ph
        self.db._execute(f"DELETE FROM push_tokens WHERE token = {ph} AND user_id = {ph}", (token, user_id))

    def tokens_for(self, user_ids: List[str]) -> List[str]:
        if not user_ids:
            return []
        ph = self.db.ph
        out: List[str] = []
        for i in range(0, len(user_ids), 500):
            chunk = user_ids[i:i + 500]
            rows = self.db._fetchall(f"SELECT token FROM push_tokens WHERE user_id IN ({', '.join([ph] * len(chunk))})", tuple(chunk))
            out += [r["token"] for r in rows]
        return out

    def send(self, user_ids: List[str], title: str, body: str, data: Optional[Dict[str, Any]] = None) -> int:
        """Queue a push to every device of these users. Returns how many devices were targeted."""
        if not self.enabled:
            return 0
        tokens = self.tokens_for(list(dict.fromkeys(user_ids)))
        if not tokens:
            return 0
        messages = [{"to": t, "title": title[:120], "body": body[:240], "sound": "default", "data": data or {}} for t in tokens]
        threading.Thread(target=self._deliver, args=(messages,), name="push", daemon=True).start()
        return len(tokens)

    def _deliver(self, messages: List[Dict[str, Any]]) -> None:
        for i in range(0, len(messages), BATCH):
            batch = messages[i:i + BATCH]
            try:
                if self._sender:
                    receipts = self._sender(batch)
                else:
                    req = urllib.request.Request(EXPO_PUSH_URL, data=json.dumps(batch).encode(), method="POST",
                                                 headers={"Content-Type": "application/json", "Accept": "application/json"})
                    with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310 - fixed https URL
                        receipts = json.loads(r.read().decode()).get("data", [])
                self._prune(batch, receipts)
            except Exception as e:
                logger.warning("push delivery failed for %d messages: %s", len(batch), e)

    def _prune(self, batch: List[Dict[str, Any]], receipts: List[Dict[str, Any]]) -> None:
        """Drop tokens Expo reports as no longer registered."""
        for msg, rec in zip(batch, receipts or []):
            if isinstance(rec, dict) and (rec.get("details") or {}).get("error") == "DeviceNotRegistered":
                self.db._execute(f"DELETE FROM push_tokens WHERE token = {self.db.ph}", (msg["to"],))

# -*- coding: utf-8 -*-
"""Referral rewards: when someone who signed up with your code buys a plan, you both get extra days."""
from __future__ import annotations

import logging
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from admiro_backend.config.settings import settings

logger = logging.getLogger("admiro.referrals")
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReferralService:
    def __init__(self, db, subscription_service):
        self.db = db
        self.subs = subscription_service

    @property
    def ph(self) -> str:
        return self.db.ph

    def code_for(self, user_id: str) -> str:
        row = self.db._fetchone(f"SELECT code FROM referral_codes WHERE user_id = {self.ph}", (user_id,))
        if row:
            return row["code"]
        for _ in range(5):
            code = "ADMIRO" + "".join(secrets.choice(_ALPHABET) for _ in range(5))
            try:
                self.db._execute(f"INSERT INTO referral_codes (user_id, code, created_at) VALUES ({self.ph}, {self.ph}, {self.ph})",
                                 (user_id, code, _now()))
                return code
            except Exception:  # code collision (or concurrent insert): try again / re-read
                row = self.db._fetchone(f"SELECT code FROM referral_codes WHERE user_id = {self.ph}", (user_id,))
                if row:
                    return row["code"]
        raise RuntimeError("could not allocate a referral code")

    def summary(self, user_id: str) -> Dict[str, Any]:
        code = self.code_for(user_id)
        rows = self.db._fetchall(f"SELECT status FROM referrals WHERE referrer_id = {self.ph}", (user_id,))
        return {"code": code, "link": f"{settings.PUBLIC_APP_URL}/signup?ref={code}",
                "invited": len(rows), "rewarded": sum(1 for r in rows if r["status"] == "rewarded"),
                "reward_days": settings.REFERRAL_REWARD_DAYS}

    def record_signup(self, referred_id: str, code: Optional[str]) -> bool:
        code = "".join(ch for ch in (code or "").upper() if ch.isalnum())
        if not code:
            return False
        row = self.db._fetchone(f"SELECT user_id FROM referral_codes WHERE code = {self.ph}", (code,))
        if not row or row["user_id"] == referred_id:
            return False
        try:
            self.db._execute(f"INSERT INTO referrals (referred_id, referrer_id, status, created_at) VALUES ({self.ph}, {self.ph}, 'pending', {self.ph})",
                             (referred_id, row["user_id"], _now()))
            return True
        except Exception:
            return False

    def reward_on_purchase(self, referred_id: str) -> bool:
        """Called after a paid activation. The pending -> rewarded flip is atomic, so a reward is granted once."""
        row = self.db._fetchone(f"SELECT referrer_id FROM referrals WHERE referred_id = {self.ph} AND status = 'pending'", (referred_id,))
        if not row:
            return False
        if self.db._execute(f"UPDATE referrals SET status = 'rewarded', rewarded_at = {self.ph} WHERE referred_id = {self.ph} AND status = 'pending'",
                            (_now(), referred_id)) != 1:
            return False
        days = settings.REFERRAL_REWARD_DAYS
        for uid in (row["referrer_id"], referred_id):
            try:
                self.subs._grant(uid, "cap_season", f"referral:{referred_id}:{uid}", days=days)
            except Exception as e:  # never fail the purchase because of a reward
                logger.warning("referral reward failed for %s: %s", uid, e)
        self.db.record_audit_event("referral_rewarded", row["referrer_id"], detail=referred_id)
        return True

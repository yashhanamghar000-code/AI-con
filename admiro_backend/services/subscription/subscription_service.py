# -*- coding: utf-8 -*-
"""
Subscription & paywall domain service.

Every product endpoint (chat, colleges, onboarding, journey, stream, option-form audit) requires an
authenticated user with an *active* subscription. This service owns:

* the plan catalogue (public),
* subscription status (``active`` until ``expires_at``; expired rows are flipped lazily),
* checkout: a server-side payment order bound to the user + plan + price, and
* activation: verifying the payment for that order exactly once, then granting the plan.

Payment providers
-----------------
``razorpay``  Orders are created through the Razorpay Orders API; activation verifies the
              ``razorpay_signature`` (HMAC-SHA256 of ``order_id|payment_id`` with the key secret).
``mock``      Instant activation for local development and tests. Refused when
              ``ENVIRONMENT`` is production/staging, so it can never hand out free access there.

Prices are in paise (integer) to avoid float rounding.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from admiro_backend.config.settings import settings
from admiro_backend.core.exceptions import (
    AuthorizationError,
    EntityNotFoundError,
    ServiceUnavailableError,
    ValidationError,
)

logger = logging.getLogger("admiro.subscription")

# Plan catalogue. Changing a price only affects new checkouts: an order stores the amount it was created with.
PLANS: List[Dict[str, Any]] = [
    {
        "id": "cap_season",
        "name": "CAP Season Pass",
        "price_paise": 49900,
        "currency": "INR",
        "duration_days": 120,
        "recommended": True,
        "features": [
            "Unlimited Admiro counselling (English, मराठी, हिंदी)",
            "College explorer with Reach / Match / Safe tiers",
            "PDF upload: scorecard, option form, seat matrix answers",
            "CAP journey tracker & document checklist",
            "Option-form blunder audit + PDF shortlist",
        ],
    },
    {
        "id": "monthly",
        "name": "Monthly",
        "price_paise": 19900,
        "currency": "INR",
        "duration_days": 30,
        "recommended": False,
        "features": [
            "Unlimited Admiro counselling (English, मराठी, हिंदी)",
            "College explorer & comparisons",
            "PDF upload & voice questions",
        ],
    },
]
_PLANS_BY_ID = {p["id"]: p for p in PLANS}
RAZORPAY_ORDERS_URL = "https://api.razorpay.com/v1/orders"


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat()


class SubscriptionService:
    def __init__(self, db_manager):
        self.db = db_manager

    # ---------------------------------------------------------------- plans
    @staticmethod
    def plans() -> List[Dict[str, Any]]:
        return [dict(p, price_display=f"₹{p['price_paise'] // 100}") for p in PLANS]

    @staticmethod
    def get_plan(plan_id: str) -> Dict[str, Any]:
        plan = _PLANS_BY_ID.get((plan_id or "").strip())
        if not plan:
            raise ValidationError("Unknown subscription plan.")
        return plan

    @property
    def provider(self) -> str:
        return settings.PAYMENT_PROVIDER

    # --------------------------------------------------------------- status
    def active_subscription(self, user_id: str) -> Optional[Dict[str, Any]]:
        now = _iso(_now())
        sub = self.db.get_active_subscription(user_id, now)
        if sub is None:
            self.db.expire_subscriptions(user_id, now)  # keep stored statuses honest
        return sub

    def is_active(self, user_id: str) -> bool:
        return self.active_subscription(user_id) is not None

    def status(self, user_id: str, role: str = "student") -> Dict[str, Any]:
        sub = self.active_subscription(user_id)
        body: Dict[str, Any] = {
            "required": settings.SUBSCRIPTION_REQUIRED,
            "active": sub is not None or role in ("admin", "counselor") or not settings.SUBSCRIPTION_REQUIRED,
            "subscription": None,
            "payment_provider": self.provider,
        }
        if sub:
            plan = _PLANS_BY_ID.get(sub["plan_id"], {})
            expires = datetime.fromisoformat(str(sub["expires_at"]))
            body["subscription"] = {
                "id": sub["id"],
                "plan_id": sub["plan_id"],
                "plan_name": plan.get("name", sub["plan_id"]),
                "status": sub["status"],
                "started_at": sub["started_at"],
                "expires_at": sub["expires_at"],
                "days_left": max(0, (expires - _now()).days),
            }
        return body

    # ------------------------------------------------------------- checkout
    def create_checkout(self, user_id: str, plan_id: str) -> Dict[str, Any]:
        plan = self.get_plan(plan_id)
        if self.provider == "mock":
            self._ensure_mock_allowed()
            order_id = f"mock_order_{secrets.token_hex(12)}"
        elif self.provider == "razorpay":
            order_id = self._razorpay_create_order(plan, user_id)
        else:
            raise ServiceUnavailableError("Payments are not configured on this server.", code="payments_unavailable")
        self.db.create_payment_order(order_id, user_id, plan["id"], plan["price_paise"], plan["currency"], self.provider)
        out = {
            "provider": self.provider,
            "order_id": order_id,
            "plan_id": plan["id"],
            "amount_paise": plan["price_paise"],
            "currency": plan["currency"],
            "description": f"Admiro — {plan['name']}",
        }
        if self.provider == "razorpay":
            out["key_id"] = settings.RAZORPAY_KEY_ID  # publishable key; the secret never leaves the server
        return out

    def activate(self, user_id: str, order_id: str, payment_id: Optional[str] = None,
                 signature: Optional[str] = None) -> Dict[str, Any]:
        order = self.db.get_payment_order(order_id or "")
        if not order:
            raise EntityNotFoundError("Payment order not found. Please start checkout again.")
        if order["user_id"] != user_id:
            raise AuthorizationError("This payment order belongs to a different account.")
        if order["provider"] != self.provider:
            raise ValidationError("This order was created with a different payment provider.")

        if self.provider == "mock":
            self._ensure_mock_allowed()
            payment_ref = f"mock:{order_id}"
        elif self.provider == "razorpay":
            if not payment_id or not signature:
                raise ValidationError("Missing payment confirmation from the payment gateway.")
            if not self.verify_razorpay_signature(order_id, payment_id, signature):
                logger.warning("subscription_signature_invalid", extra={"order": order_id})
                raise ValidationError("Payment verification failed. If money was deducted, contact support.")
            payment_ref = f"razorpay:{payment_id}"
        else:  # pragma: no cover
            raise ServiceUnavailableError("Payments are not configured on this server.", code="payments_unavailable")

        # Atomic created -> paid transition: a replayed confirmation cannot grant a second subscription.
        if self.db.mark_payment_order_paid(order_id, payment_ref) != 1:
            existing = self.db.get_subscription_by_payment_ref(payment_ref)
            if existing and existing["user_id"] == user_id:
                return self.status(user_id)
            raise ValidationError("This payment has already been used.")

        self._grant(user_id, order["plan_id"], payment_ref)
        self.db.record_audit_event("subscription_activated", user_id, detail=f"{order['plan_id']}:{payment_ref}")
        try:  # a first purchase by a referred user rewards both sides once
            from admiro_backend.container import container
            container.referral_service.reward_on_purchase(user_id)
        except Exception as e:
            logger.warning("referral reward skipped: %s", e)
        return self.status(user_id)

    # ---------------------------------------------------------------- admin
    def grant(self, user_id: str, plan_id: str, days: Optional[int] = None, granted_by: str = "admin") -> Dict[str, Any]:
        if not self.db.get_user_by_id(user_id):
            raise EntityNotFoundError("User not found.")
        plan = self.get_plan(plan_id)
        ref = f"grant:{granted_by}:{secrets.token_hex(6)}"
        self._grant(user_id, plan["id"], ref, days=days)
        self.db.record_audit_event("subscription_granted", granted_by, detail=f"{user_id}:{plan['id']}:{days or ''}")
        return self.status(user_id)

    def cancel(self, user_id: str, by: str) -> int:
        n = self.db.set_subscription_status(user_id, "cancelled", only_status="active")
        self.db.record_audit_event("subscription_cancelled", by, detail=user_id)
        return n

    # ------------------------------------------------------------- internals
    def _grant(self, user_id: str, plan_id: str, payment_ref: str, days: Optional[int] = None) -> None:
        plan = self.get_plan(plan_id)
        now = _now()
        current = self.active_subscription(user_id)
        # Renewing early stacks: the new period starts when the current one ends.
        start = max(now, datetime.fromisoformat(str(current["expires_at"]))) if current else now
        expires = start + timedelta(days=int(days or plan["duration_days"]))
        self.db.create_subscription(f"sub_{secrets.token_hex(10)}", user_id, plan["id"], _iso(start), _iso(expires),
                                    payment_ref)

    @staticmethod
    def _ensure_mock_allowed() -> None:
        if settings.is_production:
            raise ServiceUnavailableError(
                "Test payments are disabled in production. Configure PAYMENT_PROVIDER=razorpay.",
                code="payments_unavailable",
            )

    @staticmethod
    def verify_razorpay_signature(order_id: str, payment_id: str, signature: str) -> bool:
        secret = settings.RAZORPAY_KEY_SECRET
        if not secret:
            return False
        expected = hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, (signature or "").strip())

    @staticmethod
    def _razorpay_create_order(plan: Dict[str, Any], user_id: str) -> str:
        if not (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET):
            raise ServiceUnavailableError("Payments are not configured (RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET).",
                                          code="payments_unavailable")
        body = json.dumps({
            "amount": plan["price_paise"],
            "currency": plan["currency"],
            "receipt": f"admiro_{secrets.token_hex(8)}",
            "notes": {"plan_id": plan["id"], "user_id": user_id},
        }).encode()
        auth = base64.b64encode(f"{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}".encode()).decode()
        req = urllib.request.Request(RAZORPAY_ORDERS_URL, data=body, method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
        except (urllib.error.URLError, ValueError) as e:
            logger.error("razorpay_order_failed: %s", e)
            raise ServiceUnavailableError("Could not reach the payment gateway. Please try again.",
                                          code="payments_unavailable") from e
        order_id = data.get("id")
        if not order_id:
            raise ServiceUnavailableError("The payment gateway did not return an order.", code="payments_unavailable")
        return str(order_id)

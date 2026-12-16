# -*- coding: utf-8 -*-
"""Subscription / paywall API.

Public:        GET  /api/subscription/plans
Logged in:     GET  /api/subscription/status
               POST /api/subscription/checkout   {plan_id}                         -> payment order
               POST /api/subscription/activate   {order_id, payment_id, signature} -> verified activation
These stay reachable without a subscription (they are how a student gets one).
"""
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from admiro_backend.api.dependencies import Principal, get_subscription_service, require_user

router = APIRouter(prefix="/api/subscription", tags=["Subscription"])


class CheckoutRequest(BaseModel):
    plan_id: str = Field(..., max_length=48)


class ActivateRequest(BaseModel):
    order_id: str = Field(..., max_length=128)
    payment_id: Optional[str] = Field(None, max_length=128)
    signature: Optional[str] = Field(None, max_length=256)


@router.get("/plans")
def list_plans(subs=Depends(get_subscription_service)):
    return {"success": True, "plans": subs.plans(), "payment_provider": subs.provider}


@router.get("/status")
def subscription_status(principal: Principal = Depends(require_user), subs=Depends(get_subscription_service)):
    return {"success": True, **subs.status(principal.user_id, principal.role)}


@router.post("/checkout")
def checkout(req: CheckoutRequest, principal: Principal = Depends(require_user),
             subs=Depends(get_subscription_service)):
    return {"success": True, "checkout": subs.create_checkout(principal.user_id, req.plan_id)}


@router.post("/activate")
def activate(req: ActivateRequest, principal: Principal = Depends(require_user),
             subs=Depends(get_subscription_service)):
    status = subs.activate(principal.user_id, req.order_id, req.payment_id, req.signature)
    return {"success": True, **status}

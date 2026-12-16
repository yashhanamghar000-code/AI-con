# -*- coding: utf-8 -*-
"""Onboarding profile API. Requires a logged-in user with an active subscription (401 / 402)."""
from fastapi import APIRouter, Depends

from admiro_backend.api.dependencies import Principal, ensure_owner, get_onboarding_service, require_subscription
from admiro_backend.api.schemas.onboarding_schemas import OnboardingSaveRequest

router = APIRouter(prefix="/api/onboarding", tags=["Onboarding"], dependencies=[Depends(require_subscription)])


@router.post("/save")
def save_student_onboarding(
    req: OnboardingSaveRequest,
    principal: Principal = Depends(require_subscription),
    onboarding_service=Depends(get_onboarding_service),
):
    payload = req.model_dump(exclude={"token"})
    # Writes always bind to the token's user, never to a user_id in the body.
    result = onboarding_service.save_profile(
        user_id=principal.user_id, payload=payload, authenticated_user_id=principal.user_id
    )
    result["persisted"] = True
    return result


@router.get("/profile/{user_id}")
def get_student_profile(
    user_id: str,
    principal: Principal = Depends(require_subscription),
    onboarding_service=Depends(get_onboarding_service),
):
    ensure_owner(principal, user_id)
    return onboarding_service.get_profile(user_id=user_id, authenticated_user_id=user_id)

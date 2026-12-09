# -*- coding: utf-8 -*-
from typing import Optional

from fastapi import APIRouter, Depends

from neev_backend.api.dependencies import Principal, ensure_owner, get_onboarding_service, get_principal
from neev_backend.api.schemas.onboarding_schemas import OnboardingSaveRequest
from neev_backend.core.security import GUEST_ID

router = APIRouter(prefix="/api/onboarding", tags=["Onboarding"])


@router.post("/save")
def save_student_onboarding(
    req: OnboardingSaveRequest,
    principal: Optional[Principal] = Depends(get_principal),
    onboarding_service=Depends(get_onboarding_service),
):
    if principal is None:
        # Guests keep their profile client-side only; nothing is written server-side.
        return {"success": True, "user_id": GUEST_ID, "saved_step": req.current_step or 1, "persisted": False}

    payload = req.model_dump(exclude={"token"})
    result = onboarding_service.save_profile(
        user_id=principal.user_id, payload=payload, authenticated_user_id=principal.user_id
    )
    result["persisted"] = True
    return result


@router.get("/profile/{user_id}")
def get_student_profile(
    user_id: str,
    principal: Optional[Principal] = Depends(get_principal),
    onboarding_service=Depends(get_onboarding_service),
):
    if principal is None:
        if user_id != GUEST_ID:
            from neev_backend.core.exceptions import AuthenticationError
            raise AuthenticationError("Authentication required. Please log in.")
        return onboarding_service.empty_profile(GUEST_ID)

    ensure_owner(principal, user_id)
    return onboarding_service.get_profile(user_id=user_id, authenticated_user_id=user_id)

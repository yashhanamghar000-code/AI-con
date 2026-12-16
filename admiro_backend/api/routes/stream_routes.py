# -*- coding: utf-8 -*-
from fastapi import APIRouter, Depends
from admiro_backend.api.schemas.stream_schemas import StreamRecommendRequest
from admiro_backend.api.dependencies import get_onboarding_service, require_subscription

router = APIRouter(prefix="/api/stream", tags=["Stream Engine"], dependencies=[Depends(require_subscription)])

@router.post("/recommend")
def recommend_stream(req: StreamRecommendRequest, onboarding_service=Depends(get_onboarding_service)):
    return onboarding_service.calculate_stream(
        marks=req.marks,
        interests=req.interests or {},
        aptitude_scores=req.aptitude_scores or {}
    )

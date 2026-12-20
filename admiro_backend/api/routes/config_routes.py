# -*- coding: utf-8 -*-
"""Public app configuration (feature switches, maintenance, notices, Google sign-in IDs) and chat feedback."""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field

from admiro_backend.api.dependencies import Principal, require_user
from admiro_backend.container import container
from admiro_backend.core.exceptions import AuthenticationError

router = APIRouter(prefix="/api", tags=["App config"])


@router.get("/config")
def app_config(authorization: Optional[str] = Header(None),
               x_admiro_client: Optional[str] = Header(None),
               x_admiro_app_version: Optional[str] = Header(None)):
    """What the web and mobile apps should show right now. Safe to poll; holds no secrets.

    A missing, expired or foreign token is ignored here (the apps poll this before and after login)."""
    platform = (x_admiro_client or "").strip().lower() or None
    role = None
    raw = container.token_provider.extract_token_from_header(authorization, None)
    if raw:
        try:
            role = container.token_provider.decode_token(raw).get("role")
        except AuthenticationError:
            role = None
    return container.app_config.public_config(platform, role, x_admiro_app_version)


class FeedbackBody(BaseModel):
    rating: Literal[1, -1]
    query: str = Field("", max_length=1000)
    answer: str = Field("", max_length=4000)
    comment: str = Field("", max_length=500)
    language: str = Field("en", max_length=8)


@router.post("/feedback")
def chat_feedback(body: FeedbackBody, principal: Principal = Depends(require_user)):
    """Thumbs up / down on a chat answer. Shown to admins on the Chat quality page."""
    from admiro_backend.services.chat import guardrails
    query, _ = guardrails.redact_pii(body.query)
    comment, _ = guardrails.redact_pii(body.comment)
    container.app_config.repo.add_feedback(principal.user_id, body.rating, query, body.answer, comment, body.language)
    return {"success": True}

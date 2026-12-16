# -*- coding: utf-8 -*-
"""Family (parent) view, referrals, counsellor dashboard and the WhatsApp bot webhook."""
import json
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from admiro_backend.api.dependencies import Principal, require_roles, require_subscription, require_user
from admiro_backend.config.settings import settings
from admiro_backend.container import container
from admiro_backend.core.exceptions import AuthenticationError, AuthorizationError, EntityNotFoundError
from admiro_backend.services.growth.counsellor_service import CounsellorService
from admiro_backend.services.growth.student_summary import student_summary

router = APIRouter(prefix="/api", tags=["Family, referrals, counsellors, WhatsApp"])
STAFF = ("counselor", "admin")


class LinkBody(BaseModel):
    code: str = Field(..., min_length=4, max_length=16)


class NoteBody(BaseModel):
    note: str = Field(..., min_length=2, max_length=2000)
    shared: bool = True


# ----------------------------------------------------------------------- family
@router.post("/family/invite")
def family_invite(principal: Principal = Depends(require_subscription)):
    """Student: a one-time code (valid a few days) for a parent to link."""
    return {"success": True, **container.family_service.create_invite(principal.user_id)}


@router.get("/family/parents")
def family_parents(principal: Principal = Depends(require_user)):
    return {"success": True, "parents": container.family_service.parents(principal.user_id)}


@router.delete("/family/parents/{parent_id}")
def family_unlink(parent_id: str, principal: Principal = Depends(require_user)):
    container.family_service.unlink(principal.user_id, parent_id)
    return {"success": True}


@router.post("/family/link")
def family_link(body: LinkBody, principal: Principal = Depends(require_user)):
    """Parent: link with the student's code. Parents do not need their own plan."""
    return {"success": True, **container.family_service.link(principal.user_id, body.code)}


@router.get("/family/children")
def family_children(principal: Principal = Depends(require_user)):
    return {"success": True, "children": container.family_service.children(principal.user_id)}


def _child_with_plan(parent: Principal, student_id: str) -> None:
    container.family_service.ensure_linked(parent.user_id, student_id)
    if settings.SUBSCRIPTION_REQUIRED and not container.subscription_service.is_active(student_id):
        # 403, not 402: a 402 would tell the parent's own app that the *parent's* plan ended.
        raise AuthorizationError("Your child's Admiro plan has expired. Renew it to see their progress.")


@router.get("/family/children/{student_id}")
def family_child(student_id: str, principal: Principal = Depends(require_user)):
    _child_with_plan(principal, student_id)
    summary = student_summary(container, student_id)
    summary["counsellor_notes"] = container.counsellor_service.notes(student_id, include_private=False)
    return {"success": True, "student": summary}


@router.get("/family/children/{student_id}/report")
def family_child_report(student_id: str, language: str = Query("en", max_length=5), principal: Principal = Depends(require_user)):
    _child_with_plan(principal, student_id)
    pdf = container.chat_service.profile_report_pdf(student_id, language)
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="Admiro_College_Report.pdf"', "Cache-Control": "private, no-store"})


# -------------------------------------------------------------------- referrals
@router.get("/referrals/me")
def my_referrals(principal: Principal = Depends(require_user)):
    return {"success": True, **container.referral_service.summary(principal.user_id)}


# ------------------------------------------------------------------- counsellor
def _ensure_student(principal: Principal, student_id: str) -> None:
    """Counsellors work with student accounts only (not other staff or parents); admins may open any account."""
    if principal.is_admin:
        return
    user = container.db_manager.get_user_by_id(student_id)
    if not user or (user.get("role") or "student") != "student":
        raise EntityNotFoundError("Student not found.")


@router.get("/counsellor/students")
def staff_students(q: str = Query("", max_length=80), limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                   principal: Principal = Depends(require_roles(*STAFF))):
    return {"success": True, **container.counsellor_service.students(q, limit, offset)}


@router.get("/counsellor/students/{student_id}")
def staff_student(student_id: str, principal: Principal = Depends(require_roles(*STAFF))):
    _ensure_student(principal, student_id)
    summary = student_summary(container, student_id)
    summary["notes"] = container.counsellor_service.notes(student_id)
    summary["recent_chat"] = CounsellorService.recent_chat(container.db_manager, student_id)
    container.db_manager.record_audit_event("counsellor_view_student", principal.user_id, detail=student_id)
    return {"success": True, "student": summary}


@router.post("/counsellor/students/{student_id}/notes")
def staff_add_note(student_id: str, body: NoteBody, principal: Principal = Depends(require_roles(*STAFF))):
    _ensure_student(principal, student_id)
    return {"success": True, **container.counsellor_service.add_note(student_id, principal.user_id, body.note, body.shared)}


@router.get("/counsellor/insights")
def staff_insights(days: int = Query(30, ge=1, le=365), principal: Principal = Depends(require_roles(*STAFF))):
    """Popular questions, sign-ups and active plans; payment totals for admins only."""
    return {"success": True, **container.counsellor_service.insights(days, include_revenue=principal.is_admin)}


# --------------------------------------------------------------------- WhatsApp
@router.get("/whatsapp/status")
def whatsapp_status(principal: Principal = Depends(require_user)):
    return {"success": True, "display_number": settings.WHATSAPP_DISPLAY_NUMBER or None,
            **container.whatsapp_service.link_status(principal.user_id)}


@router.post("/whatsapp/link-code")
def whatsapp_link_code(principal: Principal = Depends(require_subscription)):
    return {"success": True, "display_number": settings.WHATSAPP_DISPLAY_NUMBER or None,
            **container.whatsapp_service.create_link_code(principal.user_id)}


@router.delete("/whatsapp/link")
def whatsapp_unlink(principal: Principal = Depends(require_user)):
    container.whatsapp_service.unlink(principal.user_id)
    return {"success": True}


@router.get("/whatsapp/webhook", include_in_schema=False)
def whatsapp_verify(mode: Optional[str] = Query(None, alias="hub.mode"), token: Optional[str] = Query(None, alias="hub.verify_token"),
                    challenge: Optional[str] = Query(None, alias="hub.challenge", max_length=200)):
    """Meta's one-time webhook verification handshake."""
    if mode == "subscribe" and settings.WHATSAPP_VERIFY_TOKEN and token == settings.WHATSAPP_VERIFY_TOKEN:
        return PlainTextResponse(challenge or "")
    raise AuthenticationError("Webhook verification failed.")


@router.post("/whatsapp/webhook", include_in_schema=False)
async def whatsapp_webhook(request: Request):
    raw = await request.body()
    if not container.whatsapp_service.verify_signature(raw, request.headers.get("X-Hub-Signature-256")):
        raise AuthenticationError("Invalid webhook signature.")
    try:
        payload = json.loads(raw.decode("utf-8") or "{}")
    except ValueError:
        payload = {}
    n = container.whatsapp_service.handle_payload(payload)
    return {"success": True, "received": n}  # Meta only needs a fast 200

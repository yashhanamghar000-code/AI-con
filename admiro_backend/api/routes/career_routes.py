# -*- coding: utf-8 -*-
"""Career tools (aptitude test, branch comparison, MHT-CET practice), document checker and PDF report.

Every route needs a logged-in user with an active subscription (401 / 402).
"""
from typing import Dict, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from pydantic import BaseModel, Field

from admiro_backend.api.dependencies import (
    Principal, get_career_service, get_chat_service, get_document_service, require_subscription,
)
from admiro_backend.config.settings import settings

router = APIRouter(prefix="/api", tags=["Career tools"], dependencies=[Depends(require_subscription)])


class AptitudeSubmitRequest(BaseModel):
    answers: Dict[str, int] = Field(..., description="question id -> option index (ability) or 1-5 (interest)")
    language: str = Field("en", max_length=5)


class PracticeStartRequest(BaseModel):
    subject: str = Field("mixed", max_length=16)
    count: int = Field(15, ge=5, le=45)
    weak_topics_first: bool = False


class PracticeSubmitRequest(BaseModel):
    test_id: str = Field(..., max_length=64)
    answers: Dict[str, Optional[int]] = Field(default_factory=dict)
    time_taken_seconds: Optional[int] = Field(None, ge=0, le=6 * 3600)
    language: str = Field("en", max_length=5)


# ------------------------------------------------------------------ aptitude
@router.get("/career/aptitude/questions")
def aptitude_questions(language: str = Query("en", max_length=5), career=Depends(get_career_service)):
    return {"success": True, **career.aptitude_questions(language)}


@router.post("/career/aptitude/submit")
def aptitude_submit(req: AptitudeSubmitRequest, principal: Principal = Depends(require_subscription),
                    career=Depends(get_career_service), chat_service=Depends(get_chat_service)):
    result = career.submit_aptitude(principal.user_id, req.answers, req.language,
                                    profile_repo=chat_service.profile_repo)
    return {"success": True, "result": result}


@router.get("/career/aptitude/latest")
def aptitude_latest(language: str = Query("en", max_length=5), principal: Principal = Depends(require_subscription),
                    career=Depends(get_career_service)):
    return {"success": True, "result": career.latest_aptitude(principal.user_id, language)}


# ------------------------------------------------------------------ branches
@router.get("/career/branches")
def branches(language: str = Query("en", max_length=5), career=Depends(get_career_service)):
    return {"success": True, **career.branches(language)}


# ------------------------------------------------------------------ practice
@router.get("/career/practice/meta")
def practice_meta(language: str = Query("en", max_length=5), career=Depends(get_career_service)):
    return {"success": True, **career.practice_meta(language)}


@router.post("/career/practice/start")
def practice_start(req: PracticeStartRequest, principal: Principal = Depends(require_subscription),
                   career=Depends(get_career_service)):
    return {"success": True, **career.start_practice(principal.user_id, req.subject, req.count, req.weak_topics_first)}


@router.post("/career/practice/submit")
def practice_submit(req: PracticeSubmitRequest, principal: Principal = Depends(require_subscription),
                    career=Depends(get_career_service)):
    result = career.submit_practice(principal.user_id, req.test_id, req.answers, req.time_taken_seconds, req.language)
    return {"success": True, "result": result}


@router.get("/career/practice/history")
def practice_history(principal: Principal = Depends(require_subscription), career=Depends(get_career_service)):
    return {"success": True, **career.practice_history(principal.user_id)}


# ------------------------------------------------------------------ documents
@router.post("/documents/check")
def check_document(
    file: UploadFile = File(..., description="Certificate as PDF or photo (JPG / PNG), up to 10 MB"),
    language: str = Form("en"),
    principal: Principal = Depends(require_subscription),
    doc_service=Depends(get_document_service),
    chat_service=Depends(get_chat_service),
):
    """Pre-check a CAP document: type, name match, validity dates, readability, category relevance.

    The document is also stored like a chat upload, so the student can ask questions about it.
    """
    from admiro_backend.services.documents.document_checker import check_document as run_check

    data = file.file.read(settings.PDF_UPLOAD_MAX_BYTES + 1)
    public = doc_service.ingest(principal.user_id, file.filename or "document.pdf", data, allow_images=True)
    stored = doc_service.get_for_user(public["doc_id"], principal.user_id)
    profile_ctx = {}
    try:
        profile = chat_service.profile_repo.get_by_user_id(principal.user_id)
        user_rec = chat_service.user_repo.get_by_id(principal.user_id)
        profile_ctx = chat_service.context_builder.build_context(
            user_id=principal.user_id, profile=profile or {}, user_record=user_rec) or {}
    except Exception:
        profile_ctx = {}
    result = run_check(stored, profile_ctx, language)
    return {"success": True, "document": public, "check": result}


# ------------------------------------------------------------------ report PDF
@router.get("/reports/college-list")
def college_list_report(language: str = Query("en", max_length=5),
                        principal: Principal = Depends(require_subscription),
                        chat_service=Depends(get_chat_service)):
    """Shareable college-list PDF (chance per college + option-form guide) in en / mr / hi."""
    pdf = chat_service.profile_report_pdf(principal.user_id, language)
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="Admiro_College_Report.pdf"',
                             "Cache-Control": "private, no-store"})

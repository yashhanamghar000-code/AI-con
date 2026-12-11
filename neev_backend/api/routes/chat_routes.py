# -*- coding: utf-8 -*-
"""AI counsellor routes. Every route needs a logged-in user with an active subscription (401 / 402)."""
import asyncio
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from neev_backend.api.dependencies import (
    Principal, ensure_owner, get_chat_service, get_document_service, require_subscription,
)
from neev_backend.api.schemas.chat_schemas import ChatRequest
from neev_backend.config.settings import settings
from neev_backend.core.exceptions import ValidationError

router = APIRouter(prefix="/api/chat", tags=["AI Consultant"], dependencies=[Depends(require_subscription)])


def _validate(req: ChatRequest) -> str:
    q = (req.query or "").strip()
    if not q:
        raise ValidationError("Empty query provided.")
    return q


@router.post("")
@router.post("/")
def send_chat_message(
    req: ChatRequest,
    principal: Principal = Depends(require_subscription),
    chat_service=Depends(get_chat_service),
):
    query = _validate(req)
    return chat_service.answer_query(
        query=query,
        user_id=principal.user_id,
        session_id=req.session_id,
        claims=principal.claims,
        language=req.language,
        uploaded_doc_id=req.uploaded_doc_id,
    )


@router.post("/stream")
async def stream_chat_message(
    req: ChatRequest,
    principal: Principal = Depends(require_subscription),
    chat_service=Depends(get_chat_service),
    doc_service=Depends(get_document_service),
):
    """Server-Sent Events: emits progress events while the pipeline runs, then the full answer.

    Events: ``status`` (stage updates / keep-alive every 2s), ``result`` (same JSON as
    ``POST /api/chat``), ``done``. Keeps proxies and mobile clients from timing out on
    long discovery queries and lets the UI show live progress.
    """
    query = _validate(req)
    if req.uploaded_doc_id:  # fail fast with a proper 403/404 instead of an SSE error event
        doc_service.get_for_user(req.uploaded_doc_id, principal.user_id)

    async def events():
        yield _sse("status", {"stage": "received", "message": "Understanding your question…"})
        task = asyncio.ensure_future(run_in_threadpool(
            chat_service.answer_query, query, principal.user_id, None, req.session_id, principal.claims,
            language=req.language, uploaded_doc_id=req.uploaded_doc_id,
        ))
        stages = ["Searching official CAP cutoff records…", "Ranking colleges for your profile…",
                  "Preparing your answer…"]
        i = 0
        while not task.done():
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=2.0)
            except asyncio.TimeoutError:
                yield _sse("status", {"stage": "working", "message": stages[min(i, len(stages) - 1)]})
                i += 1
        try:
            result = task.result()
            yield _sse("result", result)
        except Exception:
            yield _sse("error", {"message": "Something went wrong while analysing your question."})
        yield _sse("done", {})

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


@router.get("/history/{user_id}")
def get_student_chat_history(
    user_id: str,
    limit: int = Query(50, ge=1, le=200),
    principal: Principal = Depends(require_subscription),
    chat_service=Depends(get_chat_service),
):
    ensure_owner(principal, user_id)
    return chat_service.get_user_history(user_id=user_id, authenticated_uid=user_id, limit=limit)


@router.get("/pdf/{report_id}")
def download_shortlist_pdf(report_id: str, principal: Principal = Depends(require_subscription),
                           chat_service=Depends(get_chat_service)):
    """Report ids are unguessable capability tokens issued with a chat answer (24h TTL), bound to their owner."""
    pdf_bytes = chat_service.get_shortlist_pdf(report_id, owner=None if principal.is_admin else principal.user_id)
    if not pdf_bytes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This report has expired or does not exist. Ask for a college list in the chat again.",
        )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="Neev_College_Shortlist.pdf"',
                 "Cache-Control": "private, no-store"},
    )


# ---------------------------------------------------------------------------
# Uploaded PDFs (scorecard, option form, seat matrix, merit list, fee structure)
# ---------------------------------------------------------------------------
@router.post("/upload-pdf")
def upload_pdf(
    file: UploadFile = File(..., description="A PDF up to PDF_UPLOAD_MAX_BYTES (default 10 MB)"),
    principal: Principal = Depends(require_subscription),
    doc_service=Depends(get_document_service),
):
    """Extract text/tables from a PDF and store them (sanitised) for grounded answers.

    Send the returned ``doc_id`` as ``uploaded_doc_id`` with ``POST /api/chat``.
    """
    data = file.file.read(settings.PDF_UPLOAD_MAX_BYTES + 1)
    document = doc_service.ingest(principal.user_id, file.filename or "document.pdf", data)
    return {"success": True, "document": document}


@router.get("/documents")
def list_documents(principal: Principal = Depends(require_subscription), doc_service=Depends(get_document_service)):
    return {"success": True, "documents": doc_service.list(principal.user_id)}


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str, principal: Principal = Depends(require_subscription),
                    doc_service=Depends(get_document_service)):
    if not doc_service.delete(doc_id, principal.user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return {"success": True}


# ---------------------------------------------------------------------------
# Voice: server-side speech-to-text fallback for devices without a speech recogniser
# ---------------------------------------------------------------------------
@router.post("/transcribe")
def transcribe_audio(
    file: UploadFile = File(...),
    language: str = Form("en"),
    principal: Principal = Depends(require_subscription),
):
    from neev_backend.services.chat import speech_service
    data = file.file.read(settings.AUDIO_UPLOAD_MAX_BYTES + 1)
    text = speech_service.transcribe(data, file.filename or "audio", language)
    return {"success": True, "text": text, "language": language}

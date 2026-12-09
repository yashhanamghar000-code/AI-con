# -*- coding: utf-8 -*-
import asyncio
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from neev_backend.api.dependencies import Principal, ensure_owner, get_chat_service, get_principal
from neev_backend.api.schemas.chat_schemas import ChatRequest
from neev_backend.core.exceptions import ValidationError
from neev_backend.core.security import GUEST_ID

router = APIRouter(prefix="/api/chat", tags=["AI Consultant"])


def _validate(req: ChatRequest) -> str:
    q = (req.query or "").strip()
    if not q:
        raise ValidationError("Empty query provided.")
    return q


@router.post("")
@router.post("/")
def send_chat_message(
    req: ChatRequest,
    principal: Optional[Principal] = Depends(get_principal),
    chat_service=Depends(get_chat_service),
):
    query = _validate(req)
    return chat_service.answer_query(
        query=query,
        user_id=principal.user_id if principal else GUEST_ID,
        session_id=req.session_id,
        claims=principal.claims if principal else None,
    )


@router.post("/stream")
async def stream_chat_message(
    req: ChatRequest,
    principal: Optional[Principal] = Depends(get_principal),
    chat_service=Depends(get_chat_service),
):
    """Server-Sent Events: emits progress events while the pipeline runs, then the full answer.

    Events: ``status`` (stage updates / keep-alive every 2s), ``result`` (same JSON as
    ``POST /api/chat``), ``done``. Keeps proxies and mobile clients from timing out on
    long discovery queries and lets the UI show live progress.
    """
    query = _validate(req)
    claims = principal.claims if principal else None

    async def events():
        yield _sse("status", {"stage": "received", "message": "Understanding your question…"})
        task = asyncio.ensure_future(run_in_threadpool(
            chat_service.answer_query, query, principal.user_id if principal else GUEST_ID,
            None, req.session_id, claims,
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
    principal: Optional[Principal] = Depends(get_principal),
    chat_service=Depends(get_chat_service),
):
    if principal is None:
        if user_id != GUEST_ID:
            from neev_backend.core.exceptions import AuthenticationError
            raise AuthenticationError("Authentication required. Please log in.")
        return {"success": True, "user_id": GUEST_ID, "total_messages": 0, "history": []}
    ensure_owner(principal, user_id)
    return chat_service.get_user_history(user_id=user_id, authenticated_uid=user_id, limit=limit)


@router.get("/pdf/{report_id}")
def download_shortlist_pdf(report_id: str, chat_service=Depends(get_chat_service)):
    """Report ids are unguessable capability tokens issued with a chat answer (24h TTL)."""
    pdf_bytes = chat_service.get_shortlist_pdf(report_id)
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

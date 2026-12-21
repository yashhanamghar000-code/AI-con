# -*- coding: utf-8 -*-
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(..., max_length=4000)
    user_id: Optional[str] = Field("guest", max_length=64)
    token: Optional[str] = Field(None, max_length=4096)
    # Anonymous, client-generated id so guests keep follow-up context without an account.
    session_id: Optional[str] = Field(None, max_length=64, pattern=r"^[A-Za-z0-9_-]*$")
    stream: Optional[str] = None
    category: Optional[str] = None
    # Answer language: English, Marathi or Hindi. College names and DTE codes always stay in English.
    language: Literal["en", "mr", "hi"] = "en"
    # Ground the answer on a PDF the caller uploaded via POST /api/chat/upload-pdf.
    uploaded_doc_id: Optional[str] = Field(None, max_length=64, pattern=r"^doc_[A-Za-z0-9_-]+$")
    # Optional explicit feasibility tier filter: all | match_safe | match_only | safe_only
    feasibility_filter: Optional[Literal["all", "match_safe", "match_only", "safe_only"]] = None


class ChatResponse(BaseModel):
    success: bool
    status: str
    intent: Optional[str] = "info"
    query_type: Optional[str] = "single_college"
    matched_college: Optional[str] = None
    total_matches: Optional[int] = 0
    candidates: Optional[List[Dict[str, Any]]] = []
    message: str
    raw_evidence: Optional[str] = ""
    student_context_applied: Optional[bool] = False
    personalized_for: Optional[str] = None

# -*- coding: utf-8 -*-
"""A read-only snapshot of a student's progress, shared by the parent view and the counsellor dashboard."""
from __future__ import annotations

import json
from typing import Any, Dict


def _json(v: Any, default: Any) -> Any:
    if isinstance(v, (dict, list)):
        return v
    try:
        return json.loads(v) if v else default
    except (TypeError, ValueError):
        return default


def student_summary(container, student_id: str) -> Dict[str, Any]:
    db = container.db_manager
    ph = db.ph
    user = db.get_user_by_id(student_id) or {}
    ctx = container.admission_service.context(student_id)
    sub = container.subscription_service.status(student_id, user.get("role") or "student")

    form_row = db._fetchone(f"SELECT choices, updated_at FROM option_forms WHERE user_id = {ph}", (student_id,))
    choices = _json(form_row["choices"], []) if form_row else []

    apt = db.list_assessments(student_id, "aptitude", limit=1)
    practice = db.list_assessments(student_id, "practice", limit=5)
    allot = container.admission_service.allotment_history(student_id)[:3]
    try:
        checklist = container.db_manager._fetchall(
            f"SELECT item_key, done FROM journey_checklist WHERE user_id = {ph}", (student_id,))
    except Exception:
        checklist = []
    try:
        docs = db.list_documents(student_id)
    except Exception:
        docs = []

    top_branches = []
    if apt:
        top_branches = [{"name": b.get("name"), "fit": b.get("fit")} for b in (apt[0].get("result") or {}).get("branches", [])[:3]]
    return {
        "student_id": student_id,
        "name": ctx.get("name") or user.get("name"),
        "email": user.get("email"),
        "joined_at": user.get("created_at"),
        "last_login_at": user.get("last_login_at"),
        "plan": {"active": bool(sub.get("active")), "expires_at": (sub.get("subscription") or {}).get("expires_at"),
                 "plan_name": (sub.get("subscription") or {}).get("plan_name")},
        "profile": {"percentile": ctx.get("percentile"), "category": ctx.get("category"),
                    "branches": ctx.get("preferred_branches") or [], "locations": ctx.get("locations") or [],
                    "district": ctx.get("district")},
        "option_form": {"count": len(choices), "updated_at": form_row["updated_at"] if form_row else None,
                        "top": [{"institute_name": c.get("institute_name"), "branch": c.get("branch")} for c in choices[:10]]},
        "aptitude": {"taken_at": apt[0]["created_at"] if apt else None, "top_branches": top_branches},
        "practice": [{"score": p.get("score"), "max_score": p.get("max_score"), "taken_at": p.get("created_at"),
                      "percent": (p.get("result") or {}).get("percent")} for p in practice],
        "allotments": [{"cap_round": a["cap_round"], "institute_name": a["allotment"].get("institute_name"),
                        "branch": a["allotment"].get("branch"), "decision": a.get("decision"), "created_at": a["created_at"]}
                       for a in allot],
        "checklist": {"done": sum(1 for c in checklist if c.get("done")), "total": len(checklist)},
        "documents": [{"filename": d.get("filename"), "doc_type": d.get("doc_type"), "created_at": d.get("created_at")} for d in docs[:10]],
    }

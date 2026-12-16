# -*- coding: utf-8 -*-
"""Counsellor / admin dashboard: students, popular questions, sign-ups and payments, shared notes."""
from __future__ import annotations

import re
import secrets
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from admiro_backend.core.exceptions import EntityNotFoundError, ValidationError

_STOP = re.compile(r"\b\d{1,2}(\.\d+)?\s*(%|percentile|pct)?\b", re.I)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _norm_question(q: str) -> str:
    """Group near-identical questions: lower-case, numbers replaced, whitespace squashed."""
    q = _STOP.sub(" N ", (q or "").lower())
    return " ".join(q.split())[:120]


class CounsellorService:
    def __init__(self, db, journey_service_factory):
        self.db = db
        self._journey = journey_service_factory

    @property
    def ph(self) -> str:
        return self.db.ph

    def students(self, query: str = "", limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        ph = self.ph
        limit = max(1, min(int(limit), 200))
        where, params = "WHERE u.role = 'student'", []
        if query.strip():
            where += f" AND (LOWER(u.name) LIKE {ph} OR LOWER(u.email) LIKE {ph})"
            like = f"%{query.strip().lower()}%"
            params += [like, like]
        rows = self.db._fetchall(
            f"SELECT u.id, u.name, u.email, u.created_at, u.last_login_at, p.marks_info, p.academic_info, p.personal_info "
            f"FROM users u LEFT JOIN student_profiles p ON p.user_id = u.id {where} "
            f"ORDER BY u.created_at DESC LIMIT {limit} OFFSET {max(0, int(offset))}", tuple(params))
        total = self.db._fetchone(f"SELECT COUNT(*) AS n FROM users u {where}", tuple(params))
        now = _now().isoformat()
        out = []
        import json
        for r in rows:
            def j(v):
                try:
                    return json.loads(v) if isinstance(v, str) and v else (v or {})
                except ValueError:
                    return {}
            marks, acad, pers = j(r.get("marks_info")), j(r.get("academic_info")), j(r.get("personal_info"))
            active = self.db.get_active_subscription(r["id"], now) is not None
            out.append({"student_id": r["id"], "name": r["name"], "email": r["email"], "joined_at": r["created_at"],
                        "last_login_at": r.get("last_login_at"),
                        "percentile": marks.get("mht_cet_percentile") or marks.get("percentile"),
                        "category": acad.get("category") or pers.get("category"), "plan_active": active})
        return {"students": out, "total": int(total["n"]) if total else len(out)}

    def add_note(self, student_id: str, author_id: str, note: str, shared: bool = True) -> Dict[str, Any]:
        note = (note or "").strip()
        if not 2 <= len(note) <= 2000:
            raise ValidationError("A note must be between 2 and 2000 characters.")
        if not self.db.get_user_by_id(student_id):
            raise EntityNotFoundError("Student not found.")
        nid = "cn_" + secrets.token_urlsafe(9)
        ph = self.ph
        self.db._execute(f"INSERT INTO counsellor_notes (id, student_id, author_id, note, shared, created_at) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
                         (nid, student_id, author_id, note, 1 if shared else 0, _now().isoformat()))
        if shared:  # the student sees it in their notifications (and as a push on the app)
            self._journey().notify(student_id, "counsellor", "counsellor_note", f"Counsellor: {note[:260]}", f"{student_id}:{nid}")
        self.db.record_audit_event("counsellor_note", author_id, detail=student_id)
        return {"id": nid, "shared": shared}

    def notes(self, student_id: str, include_private: bool = True) -> List[Dict[str, Any]]:
        extra = "" if include_private else " AND n.shared = 1"
        return self.db._fetchall(
            f"SELECT n.id, n.note, n.shared, n.created_at, u.name AS author FROM counsellor_notes n "
            f"LEFT JOIN users u ON u.id = n.author_id WHERE n.student_id = {self.ph}{extra} ORDER BY n.created_at DESC LIMIT 100",
            (student_id,))

    def insights(self, days: int = 30, include_revenue: bool = False) -> Dict[str, Any]:
        ph = self.ph
        since = (_now() - timedelta(days=days)).isoformat()
        msgs = self.db._fetchall(
            f"SELECT content FROM chat_history WHERE role = 'user' AND created_at >= {ph} ORDER BY id DESC LIMIT 5000", (since,))
        counts = Counter(_norm_question(m["content"]) for m in msgs if m.get("content"))
        sample: Dict[str, str] = {}
        for m in msgs:
            sample.setdefault(_norm_question(m.get("content") or ""), (m.get("content") or "")[:160])
        popular = [{"question": sample[k], "count": n} for k, n in counts.most_common(15) if k]

        signups = self.db._fetchall(f"SELECT created_at FROM users WHERE created_at >= {ph}", (since,))
        per_day = Counter(str(r["created_at"])[:10] for r in signups)
        now = _now().isoformat()
        active = self.db._fetchone(
            f"SELECT COUNT(DISTINCT user_id) AS n FROM subscriptions WHERE status = 'active' AND expires_at > {ph}", (now,))
        out: Dict[str, Any] = {
            "days": days,
            "popular_questions": popular,
            "questions_asked": len(msgs),
            "signups_by_day": [{"date": d, "count": per_day[d]} for d in sorted(per_day)],
            "signups": len(signups),
            "active_subscriptions": int(active["n"]) if active else 0,
            "total_users": self.db.count_users(),
        }
        if include_revenue:
            paid = self.db._fetchall(
                f"SELECT plan_id, amount_paise, provider FROM payment_orders WHERE status = 'paid' AND paid_at >= {ph}", (since,))
            by_plan: Dict[str, Dict[str, int]] = {}
            for p in paid:
                b = by_plan.setdefault(p["plan_id"], {"orders": 0, "amount_paise": 0})
                b["orders"] += 1
                b["amount_paise"] += int(p["amount_paise"] or 0)
            out["payments"] = {"orders": len(paid), "amount_paise": sum(b["amount_paise"] for b in by_plan.values()),
                               "by_plan": by_plan, "includes_test_payments": any(p["provider"] == "mock" for p in paid)}
        return out

    @staticmethod
    def recent_chat(db, student_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        return [{"role": m["role"], "content": (m["content"] or "")[:600], "created_at": m.get("created_at")}
                for m in db.get_chat_history(student_id, limit=limit)]

    def student_note_count(self, student_id: str) -> Optional[int]:
        row = self.db._fetchone(f"SELECT COUNT(*) AS n FROM counsellor_notes WHERE student_id = {self.ph}", (student_id,))
        return int(row["n"]) if row else 0

# -*- coding: utf-8 -*-
"""Parent view: a student shares a one-time code; a parent account links with it and sees read-only progress."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from admiro_backend.config.settings import settings
from admiro_backend.core.exceptions import AuthorizationError, EntityNotFoundError, ValidationError

_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O/1/I/L: easy to read out on a phone call
MAX_PARENTS = 4


def _now() -> datetime:
    return datetime.now(timezone.utc)


class FamilyService:
    def __init__(self, db):
        self.db = db

    @property
    def ph(self) -> str:
        return self.db.ph

    def create_invite(self, student_id: str) -> Dict[str, Any]:
        ph = self.db.ph
        self.db._execute(f"DELETE FROM family_invites WHERE student_id = {ph} AND used_by IS NULL", (student_id,))
        code = "".join(secrets.choice(_ALPHABET) for _ in range(8))
        expires = (_now() + timedelta(hours=settings.FAMILY_INVITE_HOURS)).isoformat()
        self.db._execute(f"INSERT INTO family_invites (code, student_id, expires_at, used_by, created_at) VALUES ({ph}, {ph}, {ph}, NULL, {ph})",
                         (code, student_id, expires, _now().isoformat()))
        return {"code": code, "expires_at": expires, "link": f"{settings.PUBLIC_APP_URL}/family?code={code}"}

    def link(self, parent_id: str, code: str) -> Dict[str, Any]:
        code = "".join(ch for ch in (code or "").upper() if ch.isalnum())
        ph = self.db.ph
        inv = self.db._fetchone(f"SELECT code, student_id, expires_at, used_by FROM family_invites WHERE code = {ph}", (code,))
        if not inv or inv["used_by"] or str(inv["expires_at"]) < _now().isoformat():
            raise ValidationError("This code is invalid or has expired. Ask your child to create a new one in the app.")
        if inv["student_id"] == parent_id:
            raise ValidationError("You cannot link your own account. Share the code with your parent.")
        if self.is_linked(parent_id, inv["student_id"]):
            return {"student_id": inv["student_id"], "already_linked": True}
        n = self.db._fetchone(f"SELECT COUNT(*) AS n FROM family_links WHERE student_id = {ph}", (inv["student_id"],))
        if n and int(n["n"]) >= MAX_PARENTS:
            raise ValidationError(f"A student can share progress with at most {MAX_PARENTS} accounts.")
        self.db._execute(f"INSERT INTO family_links (parent_id, student_id, created_at) VALUES ({ph}, {ph}, {ph})",
                         (parent_id, inv["student_id"], _now().isoformat()))
        self.db._execute(f"UPDATE family_invites SET used_by = {ph} WHERE code = {ph}", (parent_id, code))
        self.db.record_audit_event("family_linked", parent_id, detail=inv["student_id"])
        return {"student_id": inv["student_id"], "already_linked": False}

    def is_linked(self, parent_id: str, student_id: str) -> bool:
        ph = self.db.ph
        return bool(self.db._fetchone(f"SELECT 1 AS x FROM family_links WHERE parent_id = {ph} AND student_id = {ph}",
                                      (parent_id, student_id)))

    def ensure_linked(self, parent_id: str, student_id: str) -> None:
        if not self.is_linked(parent_id, student_id):
            raise AuthorizationError("This student has not shared their progress with your account.")

    def children(self, parent_id: str) -> List[Dict[str, Any]]:
        rows = self.db._fetchall(
            f"SELECT l.student_id, l.created_at, u.name FROM family_links l JOIN users u ON u.id = l.student_id "
            f"WHERE l.parent_id = {self.ph} ORDER BY l.created_at", (parent_id,))
        return [{"student_id": r["student_id"], "name": r["name"], "linked_at": r["created_at"]} for r in rows]

    def parents(self, student_id: str) -> List[Dict[str, Any]]:
        rows = self.db._fetchall(
            f"SELECT l.parent_id, l.created_at, u.name, u.email FROM family_links l JOIN users u ON u.id = l.parent_id "
            f"WHERE l.student_id = {self.ph} ORDER BY l.created_at", (student_id,))
        return [{"parent_id": r["parent_id"], "name": r["name"], "email": r["email"], "linked_at": r["created_at"]} for r in rows]

    def unlink(self, student_id: str, parent_id: str) -> None:
        n = self.db._execute(f"DELETE FROM family_links WHERE student_id = {self.ph} AND parent_id = {self.ph}", (student_id, parent_id))
        if not n:
            raise EntityNotFoundError("No such linked account.")

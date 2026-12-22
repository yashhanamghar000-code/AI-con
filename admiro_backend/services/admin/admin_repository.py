# -*- coding: utf-8 -*-
"""SQL for the admin panel: admin accounts, app settings, announcements, chat feedback, user search and stats.

Works on the unified ``DatabaseManager`` (SQLite or PostgreSQL); all values are bound parameters.
"""

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("admiro.admin")


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat()


def days_ago(days: int) -> str:
    return (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)).isoformat()


def _plain(row: Dict[str, Any]) -> Dict[str, Any]:
    """Timestamps from PostgreSQL come back as datetime objects; the API sends strings."""
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in row.items()}


_ADMIN_COLUMNS = ("id, username, name, password_hash, role, status, totp_secret, totp_enabled, token_version, "
                  "failed_attempts, locked_until, last_login_at, created_by, created_at")
_USER_LIST_COLUMNS = "id, name, email, role, status, status_reason, auth_provider, created_at, last_login_at"


class AdminRepository:
    def __init__(self, db):
        self.db = db

    @property
    def ph(self) -> str:
        return self.db.ph

    def _one(self, sql: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
        row = self.db._fetchone(sql, params)
        return _plain(row) if row else None

    def _all(self, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
        return [_plain(r) for r in self.db._fetchall(sql, params)]

    def _count(self, sql: str, params: tuple = ()) -> int:
        row = self.db._fetchone(sql, params)
        return int(list(row.values())[0] or 0) if row else 0

    # ---------------------------------------------------------- admin accounts
    def get_admin(self, admin_id: str) -> Optional[Dict[str, Any]]:
        return self._one(f"SELECT {_ADMIN_COLUMNS} FROM admin_accounts WHERE id = {self.ph}", (admin_id,))

    def get_admin_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        return self._one(f"SELECT {_ADMIN_COLUMNS} FROM admin_accounts WHERE username = {self.ph}",
                         (username.strip().lower(),))

    def list_admins(self) -> List[Dict[str, Any]]:
        return self._all(f"SELECT {_ADMIN_COLUMNS} FROM admin_accounts ORDER BY created_at")

    def create_admin(self, admin_id: str, username: str, name: str, password_hash: str, role: str,
                     created_by: Optional[str]) -> None:
        ph = self.ph
        self.db._execute(
            f"INSERT INTO admin_accounts (id, username, name, password_hash, role, status, totp_enabled, token_version, "
            f"failed_attempts, created_by, created_at) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, 'active', 0, 0, 0, {ph}, {ph})",
            (admin_id, username.strip().lower(), name.strip(), password_hash, role, created_by, utcnow()))

    _ADMIN_FIELDS = {"username", "name", "password_hash", "role", "status", "totp_secret", "totp_enabled", "failed_attempts",
                     "locked_until", "last_login_at"}

    def update_admin(self, admin_id: str, bump_token_version: bool = False, **fields: Any) -> int:
        cols = [k for k in fields if k in self._ADMIN_FIELDS]
        if not cols and not bump_token_version:
            return 0
        sets = [f"{c} = {self.ph}" for c in cols]
        if bump_token_version:
            sets.append("token_version = token_version + 1")
        return self.db._execute(f"UPDATE admin_accounts SET {', '.join(sets)} WHERE id = {self.ph}",
                                tuple(fields[c] for c in cols) + (admin_id,))

    # ------------------------------------------------------------ app settings
    def get_setting(self, key: str) -> Optional[Any]:
        row = self._one(f"SELECT value FROM app_settings WHERE key = {self.ph}", (key,))
        if not row:
            return None
        try:
            return json.loads(row["value"])
        except (TypeError, ValueError):
            return None

    def all_settings(self) -> Dict[str, Dict[str, Any]]:
        out = {}
        for r in self._all("SELECT key, value, updated_at, updated_by FROM app_settings"):
            try:
                value = json.loads(r["value"])
            except (TypeError, ValueError):
                continue
            out[r["key"]] = {"value": value, "updated_at": r["updated_at"], "updated_by": r["updated_by"]}
        return out

    def set_setting(self, key: str, value: Any, updated_by: Optional[str]) -> None:
        ph = self.ph
        raw = json.dumps(value, ensure_ascii=False)
        if self.db.is_postgres:
            sql = (f"INSERT INTO app_settings (key, value, updated_at, updated_by) VALUES ({ph}, {ph}, {ph}, {ph}) "
                   "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at, "
                   "updated_by = EXCLUDED.updated_by")
        else:
            sql = f"INSERT OR REPLACE INTO app_settings (key, value, updated_at, updated_by) VALUES ({ph}, {ph}, {ph}, {ph})"
        self.db._execute(sql, (key, raw, utcnow(), updated_by))

    # ----------------------------------------------------------- announcements
    def list_announcements(self, active_only: bool = False) -> List[Dict[str, Any]]:
        where = "WHERE active = 1" if active_only else ""
        rows = self._all(f"SELECT id, title, body, level, audience, active, starts_at, ends_at, created_by, created_at "
                         f"FROM announcements {where} ORDER BY created_at DESC")
        for r in rows:
            for k in ("title", "body"):
                try:
                    r[k] = json.loads(r[k])
                except (TypeError, ValueError):
                    r[k] = {"en": r[k]}
            r["active"] = bool(r["active"])
        return rows

    def create_announcement(self, ann: Dict[str, Any]) -> None:
        ph = self.ph
        self.db._execute(
            f"INSERT INTO announcements (id, title, body, level, audience, active, starts_at, ends_at, created_by, created_at) "
            f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
            (ann["id"], json.dumps(ann["title"], ensure_ascii=False), json.dumps(ann["body"], ensure_ascii=False),
             ann["level"], ann["audience"], 1 if ann.get("active", True) else 0, ann.get("starts_at"),
             ann.get("ends_at"), ann.get("created_by"), utcnow()))

    def set_announcement_active(self, ann_id: str, active: bool) -> int:
        return self.db._execute(f"UPDATE announcements SET active = {self.ph} WHERE id = {self.ph}",
                                (1 if active else 0, ann_id))

    def delete_announcement(self, ann_id: str) -> int:
        return self.db._execute(f"DELETE FROM announcements WHERE id = {self.ph}", (ann_id,))

    # ------------------------------------------------------------ chat feedback
    def add_feedback(self, user_id: str, rating: int, query: str, answer: str, comment: str, language: str) -> None:
        ph = self.ph
        self.db._execute(
            f"INSERT INTO chat_feedback (user_id, rating, query, answer, comment, language, created_at) "
            f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
            (user_id, rating, query[:1000], answer[:2000], comment[:500], language[:8], utcnow()))

    def list_feedback(self, rating: Optional[int] = None, limit: int = 50) -> List[Dict[str, Any]]:
        where, params = "", ()
        if rating is not None:
            where, params = f"WHERE rating = {self.ph}", (rating,)
        return self._all(f"SELECT id, user_id, rating, query, answer, comment, language, created_at FROM chat_feedback "
                         f"{where} ORDER BY id DESC LIMIT {int(limit)}", params)

    def feedback_counts(self, since: str) -> Dict[str, int]:
        rows = self._all(f"SELECT rating, COUNT(*) AS n FROM chat_feedback WHERE created_at >= {self.ph} GROUP BY rating",
                         (since,))
        counts = {"up": 0, "down": 0}
        for r in rows:
            counts["up" if int(r["rating"]) > 0 else "down"] += int(r["n"])
        return counts

    # -------------------------------------------------------------------- users
    def search_users(self, q: str = "", role: str = "", status: str = "", provider: str = "",
                     limit: int = 25, offset: int = 0) -> Tuple[List[Dict[str, Any]], int]:
        ph, where, params = self.ph, [], []
        if q:
            where.append(f"(LOWER(email) LIKE {ph} OR LOWER(name) LIKE {ph} OR id = {ph})")
            like = f"%{q.strip().lower()}%"
            params += [like, like, q.strip()]
        for col, val in (("role", role), ("status", status), ("auth_provider", provider)):
            if val:
                where.append(f"{col} = {ph}")
                params.append(val)
        clause = f"WHERE {' AND '.join(where)}" if where else ""
        total = self._count(f"SELECT COUNT(*) AS n FROM users {clause}", tuple(params))
        rows = self._all(f"SELECT {_USER_LIST_COLUMNS} FROM users {clause} ORDER BY created_at DESC "
                         f"LIMIT {int(limit)} OFFSET {int(offset)}", tuple(params))
        ids = [r["id"] for r in rows]
        if ids:
            marks = ", ".join([ph] * len(ids))
            counts = {r["user_id"]: int(r["n"]) for r in self._all(
                f"SELECT user_id, COUNT(*) AS n FROM chat_history WHERE role = 'user' AND user_id IN ({marks}) "
                f"GROUP BY user_id", tuple(ids))}
            for r in rows:
                r["questions"] = counts.get(r["id"], 0)
        return rows, total

    def user_activity(self, user_id: str) -> Dict[str, Any]:
        ph = self.ph
        q = self._count(f"SELECT COUNT(*) AS n FROM chat_history WHERE user_id = {ph} AND role = 'user'", (user_id,))
        last = self._one(f"SELECT MAX(created_at) AS t FROM chat_history WHERE user_id = {ph}", (user_id,))
        statuses = self._all(f"SELECT status, COUNT(*) AS n FROM chat_history WHERE user_id = {ph} AND role = 'assistant' "
                             f"GROUP BY status", (user_id,))
        colleges = self._all(f"SELECT matched_college AS college, COUNT(*) AS n FROM chat_history WHERE user_id = {ph} "
                             f"AND matched_college IS NOT NULL AND matched_college <> '' GROUP BY matched_college "
                             f"ORDER BY n DESC LIMIT 5", (user_id,))

        def safe(sql: str) -> int:
            try:
                return self._count(sql, (user_id,))
            except Exception:  # table not created on an old database
                return 0
        return {
            "questions": q,
            "last_question_at": (last or {}).get("t"),
            "answers_by_status": {str(r["status"] or "answered"): int(r["n"]) for r in statuses},
            "top_colleges": [{"college": r["college"], "count": int(r["n"])} for r in colleges],
            "allotments_checked": safe(f"SELECT COUNT(*) AS n FROM cap_allotments WHERE user_id = {ph}"),
            "option_form_saved": safe(f"SELECT COUNT(*) AS n FROM option_forms WHERE user_id = {ph}") > 0,
            "documents": safe(f"SELECT COUNT(*) AS n FROM uploaded_documents WHERE user_id = {ph}"),
            "feedback_given": safe(f"SELECT COUNT(*) AS n FROM chat_feedback WHERE user_id = {ph}"),
        }

    def user_chats(self, user_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        return self._all(f"SELECT role, content, status, matched_college, created_at FROM chat_history "
                         f"WHERE user_id = {self.ph} ORDER BY id DESC LIMIT {int(limit)}", (user_id,))[::-1]

    # -------------------------------------------------------------------- stats
    def _per_day(self, table: str, since: str, extra: str = "") -> Dict[str, int]:
        # created_at is ISO text on SQLite and a timestamp on PostgreSQL; the first 10 characters are the day.
        day = "SUBSTR(CAST(created_at AS TEXT), 1, 10)" if self.db.is_postgres else "SUBSTR(created_at, 1, 10)"
        rows = self._all(f"SELECT {day} AS d, COUNT(*) AS n FROM {table} WHERE created_at >= {self.ph} {extra} "
                         f"GROUP BY d ORDER BY d", (since,))
        return {str(r["d"]): int(r["n"]) for r in rows}

    def overview_counts(self, days: int = 14) -> Dict[str, Any]:
        ph = self.ph
        since = days_ago(days)
        return {
            "users_total": self._count("SELECT COUNT(*) AS n FROM users"),
            "users_by_role": {r["role"]: int(r["n"]) for r in self._all("SELECT role, COUNT(*) AS n FROM users GROUP BY role")},
            "users_by_status": {r["status"]: int(r["n"]) for r in self._all("SELECT status, COUNT(*) AS n FROM users GROUP BY status")},
            "users_by_provider": {r["auth_provider"]: int(r["n"]) for r in self._all(
                "SELECT auth_provider, COUNT(*) AS n FROM users GROUP BY auth_provider")},
            "active_1d": self._count(f"SELECT COUNT(*) AS n FROM users WHERE last_login_at >= {ph}", (days_ago(1),)),
            "active_7d": self._count(f"SELECT COUNT(*) AS n FROM users WHERE last_login_at >= {ph}", (days_ago(7),)),
            "signups_per_day": self._per_day("users", since),
            "questions_per_day": self._per_day("chat_history", since, "AND role = 'user'"),
            "questions_total": self._count("SELECT COUNT(*) AS n FROM chat_history WHERE role = 'user'"),
            "answers_by_status": {str(r["status"] or "answered"): int(r["n"]) for r in self._all(
                f"SELECT status, COUNT(*) AS n FROM chat_history WHERE role = 'assistant' AND created_at >= {ph} "
                f"GROUP BY status", (since,))},
        }

    def unanswered(self, limit: int = 30) -> List[Dict[str, Any]]:
        """Assistant replies that were not a normal answer, each with the question that came before it."""
        ph = self.ph
        rows = self._all(
            f"SELECT a.id, a.user_id, a.status, a.created_at, "
            f"(SELECT q.content FROM chat_history q WHERE q.user_id = a.user_id AND q.id < a.id AND q.role = 'user' "
            f" ORDER BY q.id DESC LIMIT 1) AS question "
            f"FROM chat_history a WHERE a.role = 'assistant' AND a.status IS NOT NULL "
            f"AND a.status NOT IN ({ph}, {ph}, {ph}) ORDER BY a.id DESC LIMIT {int(limit)}",
            ("answered", "cache_hit", "evidence_only"))
        return rows

    def tool_usage(self, since: str) -> Dict[str, int]:
        out = {}
        for name, sql in (
            ("allotment_advisor", f"SELECT COUNT(*) AS n FROM cap_allotments WHERE created_at >= {self.ph}"),
            ("option_forms_saved", f"SELECT COUNT(*) AS n FROM option_forms WHERE updated_at >= {self.ph}"),
            ("pdf_uploads", f"SELECT COUNT(*) AS n FROM uploaded_documents WHERE created_at >= {self.ph}"),
        ):
            try:
                out[name] = self._count(sql, (since,))
            except Exception:
                out[name] = 0
        return out

    # -------------------------------------------------------------------- audit
    def audit(self, event: str = "", user_id: str = "", prefix: str = "", limit: int = 100,
              offset: int = 0) -> Tuple[List[Dict[str, Any]], int]:
        ph, where, params = self.ph, [], []
        if event:
            where.append(f"event = {ph}")
            params.append(event)
        if prefix:
            where.append(f"event LIKE {ph}")
            params.append(prefix + "%")
        if user_id:
            where.append(f"user_id = {ph}")
            params.append(user_id)
        clause = f"WHERE {' AND '.join(where)}" if where else ""
        total = self._count(f"SELECT COUNT(*) AS n FROM audit_events {clause}", tuple(params))
        rows = self._all(f"SELECT id, user_id, event, ip, detail, created_at FROM audit_events {clause} "
                         f"ORDER BY id DESC LIMIT {int(limit)} OFFSET {int(offset)}", tuple(params))
        return rows, total

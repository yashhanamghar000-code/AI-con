# -*- coding: utf-8 -*-
"""
Admiro Unified Database Engine.

* PostgreSQL (``DATABASE_URL``) with a thread-safe connection pool, or
* SQLite (local fallback) in WAL mode with a busy timeout.

Schema changes are applied by a small versioned migration runner
(``schema_migrations`` table) so existing databases upgrade in place on boot.
Add new migrations to ``MIGRATIONS`` — never edit an applied one.

Every profile and chat record is bound to the authenticated ``user_id``
extracted from verified JWTs by the API layer.
"""

import json
import logging
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SQLITE_PATH = Path(os.environ.get("SQLITE_PATH") or (PROJECT_ROOT / "admiro_app.db"))

logger = logging.getLogger("admiro.db")


def _utcnow() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat()


class _PooledConnection:
    """Proxy that returns a psycopg2 connection to its pool on ``close()``."""

    def __init__(self, pool, conn):
        self._pool = pool
        self._conn = conn
        self._closed = False

    def close(self):
        if not self._closed:
            self._closed = True
            try:
                self._pool.putconn(self._conn)
            except Exception:
                try:
                    self._conn.close()
                except Exception:
                    pass

    def __getattr__(self, item):
        return getattr(self._conn, item)


# --------------------------------------------------------------------------
# Migrations: (version, description, sqlite_statements, postgres_statements)
# --------------------------------------------------------------------------
MIGRATIONS = [
    (
        1,
        "base schema: users, student_profiles, chat_history",
        [
            """CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL, created_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS student_profiles (
                user_id TEXT PRIMARY KEY, personal_info TEXT, academic_info TEXT, marks_info TEXT,
                interests_info TEXT, aptitude_results TEXT, stream_recommendation TEXT,
                selected_stream TEXT, current_step INTEGER DEFAULT 1, is_confirmed INTEGER DEFAULT 0,
                updated_at TEXT NOT NULL, FOREIGN KEY (user_id) REFERENCES users (id))""",
            """CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, role TEXT NOT NULL,
                content TEXT NOT NULL, status TEXT, matched_college TEXT, evidence TEXT,
                created_at TEXT NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_chat_user_id ON chat_history (user_id)",
            "CREATE INDEX IF NOT EXISTS idx_users_email ON users (email)",
        ],
        [
            """CREATE TABLE IF NOT EXISTS users (
                id VARCHAR(64) PRIMARY KEY, name VARCHAR(255) NOT NULL, email VARCHAR(255) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP)""",
            """CREATE TABLE IF NOT EXISTS student_profiles (
                user_id VARCHAR(64) PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                personal_info TEXT, academic_info TEXT, marks_info TEXT, interests_info TEXT,
                aptitude_results TEXT, stream_recommendation TEXT, selected_stream VARCHAR(128),
                current_step INTEGER DEFAULT 1, is_confirmed INTEGER DEFAULT 0,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP)""",
            """CREATE TABLE IF NOT EXISTS chat_history (
                id SERIAL PRIMARY KEY, user_id VARCHAR(64) NOT NULL, role VARCHAR(32) NOT NULL,
                content TEXT NOT NULL, status VARCHAR(64), matched_college TEXT, evidence TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP)""",
            "CREATE INDEX IF NOT EXISTS idx_chat_user_id ON chat_history (user_id)",
            "CREATE INDEX IF NOT EXISTS idx_users_email ON users (email)",
        ],
    ),
    (
        2,
        "users: role, token_version, last_login_at, consent_at (RBAC, revocation, DPDP consent)",
        [
            "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'student'",
            "ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN last_login_at TEXT",
            "ALTER TABLE users ADD COLUMN consent_at TEXT",
        ],
        [
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(32) NOT NULL DEFAULT 'student'",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login_at TIMESTAMP WITH TIME ZONE",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS consent_at TIMESTAMP WITH TIME ZONE",
        ],
    ),
    (
        3,
        "audit_events table + composite chat index",
        [
            """CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, event TEXT NOT NULL,
                ip TEXT, detail TEXT, created_at TEXT NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_events (user_id, created_at)",
            "CREATE INDEX IF NOT EXISTS idx_chat_user_id_id ON chat_history (user_id, id)",
        ],
        [
            """CREATE TABLE IF NOT EXISTS audit_events (
                id SERIAL PRIMARY KEY, user_id VARCHAR(64), event VARCHAR(64) NOT NULL,
                ip VARCHAR(64), detail TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP)""",
            "CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_events (user_id, created_at)",
            "CREATE INDEX IF NOT EXISTS idx_chat_user_id_id ON chat_history (user_id, id)",
        ],
    ),
    (
        4,
        "journey: official events, revisions, refresh log, per-user checklist, deduped notifications",
        [
            """CREATE TABLE IF NOT EXISTS journey_events (
                event_id TEXT PRIMARY KEY, cycle_year TEXT NOT NULL, event_type TEXT NOT NULL,
                title TEXT NOT NULL, description TEXT, source_url TEXT NOT NULL,
                scheduled_start TEXT, scheduled_end TEXT, actual_date TEXT,
                status TEXT NOT NULL DEFAULT 'scheduled', content_hash TEXT NOT NULL,
                revision INTEGER NOT NULL DEFAULT 1, first_seen_at TEXT NOT NULL,
                last_verified_at TEXT NOT NULL, last_changed_at TEXT NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_journey_year ON journey_events (cycle_year, scheduled_start)",
            """CREATE TABLE IF NOT EXISTS journey_event_revisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT NOT NULL, revision INTEGER NOT NULL,
                snapshot TEXT NOT NULL, changed_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS journey_refresh_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT, source_url TEXT NOT NULL, checked_at TEXT NOT NULL,
                outcome TEXT NOT NULL, detail TEXT)""",
            """CREATE TABLE IF NOT EXISTS journey_checklist (
                user_id TEXT NOT NULL, item_key TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL, PRIMARY KEY (user_id, item_key))""",
            """CREATE TABLE IF NOT EXISTS journey_notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, event_id TEXT NOT NULL,
                kind TEXT NOT NULL, message TEXT NOT NULL, dedupe_key TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL, read_at TEXT)""",
            "CREATE INDEX IF NOT EXISTS idx_journey_notif_user ON journey_notifications (user_id, created_at)",
        ],
        [
            """CREATE TABLE IF NOT EXISTS journey_events (
                event_id VARCHAR(64) PRIMARY KEY, cycle_year VARCHAR(16) NOT NULL, event_type VARCHAR(48) NOT NULL,
                title TEXT NOT NULL, description TEXT, source_url TEXT NOT NULL,
                scheduled_start VARCHAR(32), scheduled_end VARCHAR(32), actual_date VARCHAR(32),
                status VARCHAR(24) NOT NULL DEFAULT 'scheduled', content_hash VARCHAR(64) NOT NULL,
                revision INTEGER NOT NULL DEFAULT 1, first_seen_at VARCHAR(40) NOT NULL,
                last_verified_at VARCHAR(40) NOT NULL, last_changed_at VARCHAR(40) NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_journey_year ON journey_events (cycle_year, scheduled_start)",
            """CREATE TABLE IF NOT EXISTS journey_event_revisions (
                id SERIAL PRIMARY KEY, event_id VARCHAR(64) NOT NULL, revision INTEGER NOT NULL,
                snapshot TEXT NOT NULL, changed_at VARCHAR(40) NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS journey_refresh_log (
                id SERIAL PRIMARY KEY, source_url TEXT NOT NULL, checked_at VARCHAR(40) NOT NULL,
                outcome VARCHAR(32) NOT NULL, detail TEXT)""",
            """CREATE TABLE IF NOT EXISTS journey_checklist (
                user_id VARCHAR(64) NOT NULL, item_key VARCHAR(64) NOT NULL, done INTEGER NOT NULL DEFAULT 0,
                updated_at VARCHAR(40) NOT NULL, PRIMARY KEY (user_id, item_key))""",
            """CREATE TABLE IF NOT EXISTS journey_notifications (
                id SERIAL PRIMARY KEY, user_id VARCHAR(64) NOT NULL, event_id VARCHAR(64) NOT NULL,
                kind VARCHAR(32) NOT NULL, message TEXT NOT NULL, dedupe_key VARCHAR(160) NOT NULL UNIQUE,
                created_at VARCHAR(40) NOT NULL, read_at VARCHAR(40))""",
            "CREATE INDEX IF NOT EXISTS idx_journey_notif_user ON journey_notifications (user_id, created_at)",
        ],
    ),
    (
        5,
        "subscriptions, payment orders, uploaded PDF documents (paywall + document-grounded chat)",
        [
            """CREATE TABLE IF NOT EXISTS subscriptions (
                id TEXT PRIMARY KEY, user_id TEXT NOT NULL, plan_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active', started_at TEXT NOT NULL, expires_at TEXT NOT NULL,
                payment_ref TEXT UNIQUE, created_at TEXT NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_subscriptions_user ON subscriptions (user_id, expires_at)",
            """CREATE TABLE IF NOT EXISTS payment_orders (
                order_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, plan_id TEXT NOT NULL,
                amount_paise INTEGER NOT NULL, currency TEXT NOT NULL DEFAULT 'INR', provider TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'created', payment_ref TEXT, created_at TEXT NOT NULL, paid_at TEXT)""",
            "CREATE INDEX IF NOT EXISTS idx_payment_orders_user ON payment_orders (user_id, created_at)",
            """CREATE TABLE IF NOT EXISTS uploaded_documents (
                doc_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, filename TEXT NOT NULL, page_count INTEGER NOT NULL,
                doc_type TEXT, summary TEXT, pages TEXT NOT NULL, facts TEXT, char_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_uploaded_docs_user ON uploaded_documents (user_id, created_at)",
        ],
        [
            """CREATE TABLE IF NOT EXISTS subscriptions (
                id VARCHAR(64) PRIMARY KEY, user_id VARCHAR(64) NOT NULL, plan_id VARCHAR(48) NOT NULL,
                status VARCHAR(24) NOT NULL DEFAULT 'active', started_at VARCHAR(40) NOT NULL,
                expires_at VARCHAR(40) NOT NULL, payment_ref VARCHAR(128) UNIQUE, created_at VARCHAR(40) NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_subscriptions_user ON subscriptions (user_id, expires_at)",
            """CREATE TABLE IF NOT EXISTS payment_orders (
                order_id VARCHAR(64) PRIMARY KEY, user_id VARCHAR(64) NOT NULL, plan_id VARCHAR(48) NOT NULL,
                amount_paise INTEGER NOT NULL, currency VARCHAR(8) NOT NULL DEFAULT 'INR', provider VARCHAR(24) NOT NULL,
                status VARCHAR(24) NOT NULL DEFAULT 'created', payment_ref VARCHAR(128), created_at VARCHAR(40) NOT NULL,
                paid_at VARCHAR(40))""",
            "CREATE INDEX IF NOT EXISTS idx_payment_orders_user ON payment_orders (user_id, created_at)",
            """CREATE TABLE IF NOT EXISTS uploaded_documents (
                doc_id VARCHAR(64) PRIMARY KEY, user_id VARCHAR(64) NOT NULL, filename VARCHAR(255) NOT NULL,
                page_count INTEGER NOT NULL, doc_type VARCHAR(48), summary TEXT, pages TEXT NOT NULL, facts TEXT,
                char_count INTEGER NOT NULL DEFAULT 0, created_at VARCHAR(40) NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_uploaded_docs_user ON uploaded_documents (user_id, created_at)",
        ],
    ),
    (
        6,
        "assessment attempts (aptitude test, MHT-CET practice tests)",
        [
            """CREATE TABLE IF NOT EXISTS assessment_attempts (
                id TEXT PRIMARY KEY, user_id TEXT NOT NULL, kind TEXT NOT NULL, score REAL,
                max_score REAL, result TEXT NOT NULL, created_at TEXT NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_assessment_user ON assessment_attempts (user_id, kind, created_at)",
        ],
        [
            """CREATE TABLE IF NOT EXISTS assessment_attempts (
                id VARCHAR(64) PRIMARY KEY, user_id VARCHAR(64) NOT NULL, kind VARCHAR(24) NOT NULL,
                score DOUBLE PRECISION, max_score DOUBLE PRECISION, result TEXT NOT NULL,
                created_at VARCHAR(40) NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_assessment_user ON assessment_attempts (user_id, kind, created_at)",
        ],
    ),
    (
        7,
        "admission tools, family links, referrals, counsellor notes, push tokens, WhatsApp links",
        [
            """CREATE TABLE IF NOT EXISTS option_forms (
                user_id TEXT PRIMARY KEY, choices TEXT NOT NULL, updated_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS cap_allotments (
                id TEXT PRIMARY KEY, user_id TEXT NOT NULL, cap_round INTEGER NOT NULL, payload TEXT NOT NULL, advice TEXT NOT NULL, created_at TEXT NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_cap_allotments_user ON cap_allotments (user_id, created_at)",
            """CREATE TABLE IF NOT EXISTS push_tokens (
                token TEXT PRIMARY KEY, user_id TEXT NOT NULL, platform TEXT NOT NULL, language TEXT, created_at TEXT NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_push_tokens_user ON push_tokens (user_id)",
            """CREATE TABLE IF NOT EXISTS family_invites (
                code TEXT PRIMARY KEY, student_id TEXT NOT NULL, expires_at TEXT NOT NULL, used_by TEXT, created_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS family_links (
                parent_id TEXT NOT NULL, student_id TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY (parent_id, student_id))""",
            "CREATE INDEX IF NOT EXISTS idx_family_links_student ON family_links (student_id)",
            """CREATE TABLE IF NOT EXISTS referral_codes (
                user_id TEXT PRIMARY KEY, code TEXT UNIQUE NOT NULL, created_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS referrals (
                referred_id TEXT PRIMARY KEY, referrer_id TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, rewarded_at TEXT)""",
            "CREATE INDEX IF NOT EXISTS idx_referrals_referrer ON referrals (referrer_id)",
            """CREATE TABLE IF NOT EXISTS counsellor_notes (
                id TEXT PRIMARY KEY, student_id TEXT NOT NULL, author_id TEXT NOT NULL, note TEXT NOT NULL, shared INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_counsellor_notes_student ON counsellor_notes (student_id, created_at)",
            """CREATE TABLE IF NOT EXISTS whatsapp_links (
                phone TEXT PRIMARY KEY, user_id TEXT NOT NULL, language TEXT, linked_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS whatsapp_link_codes (
                code TEXT PRIMARY KEY, user_id TEXT NOT NULL, expires_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS whatsapp_seen (
                message_id TEXT PRIMARY KEY, seen_at TEXT NOT NULL)""",
        ],
        [
            """CREATE TABLE IF NOT EXISTS option_forms (
                user_id VARCHAR(64) PRIMARY KEY, choices TEXT NOT NULL, updated_at VARCHAR(40) NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS cap_allotments (
                id VARCHAR(64) PRIMARY KEY, user_id VARCHAR(64) NOT NULL, cap_round INTEGER NOT NULL, payload TEXT NOT NULL, advice TEXT NOT NULL, created_at VARCHAR(40) NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_cap_allotments_user ON cap_allotments (user_id, created_at)",
            """CREATE TABLE IF NOT EXISTS push_tokens (
                token VARCHAR(255) PRIMARY KEY, user_id VARCHAR(64) NOT NULL, platform VARCHAR(48) NOT NULL, language VARCHAR(48), created_at VARCHAR(40) NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_push_tokens_user ON push_tokens (user_id)",
            """CREATE TABLE IF NOT EXISTS family_invites (
                code VARCHAR(48) PRIMARY KEY, student_id VARCHAR(64) NOT NULL, expires_at VARCHAR(40) NOT NULL, used_by VARCHAR(64), created_at VARCHAR(40) NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS family_links (
                parent_id VARCHAR(64) NOT NULL, student_id VARCHAR(64) NOT NULL, created_at VARCHAR(40) NOT NULL, PRIMARY KEY (parent_id, student_id))""",
            "CREATE INDEX IF NOT EXISTS idx_family_links_student ON family_links (student_id)",
            """CREATE TABLE IF NOT EXISTS referral_codes (
                user_id VARCHAR(64) PRIMARY KEY, code VARCHAR(48) UNIQUE NOT NULL, created_at VARCHAR(40) NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS referrals (
                referred_id VARCHAR(64) PRIMARY KEY, referrer_id VARCHAR(64) NOT NULL, status VARCHAR(48) NOT NULL, created_at VARCHAR(40) NOT NULL, rewarded_at VARCHAR(40))""",
            "CREATE INDEX IF NOT EXISTS idx_referrals_referrer ON referrals (referrer_id)",
            """CREATE TABLE IF NOT EXISTS counsellor_notes (
                id VARCHAR(64) PRIMARY KEY, student_id VARCHAR(64) NOT NULL, author_id VARCHAR(64) NOT NULL, note TEXT NOT NULL, shared INTEGER NOT NULL DEFAULT 1, created_at VARCHAR(40) NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_counsellor_notes_student ON counsellor_notes (student_id, created_at)",
            """CREATE TABLE IF NOT EXISTS whatsapp_links (
                phone VARCHAR(48) PRIMARY KEY, user_id VARCHAR(64) NOT NULL, language VARCHAR(48), linked_at VARCHAR(40) NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS whatsapp_link_codes (
                code VARCHAR(48) PRIMARY KEY, user_id VARCHAR(64) NOT NULL, expires_at VARCHAR(40) NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS whatsapp_seen (
                message_id VARCHAR(255) PRIMARY KEY, seen_at VARCHAR(40) NOT NULL)""",
        ],
    ),
    (
        8,
        "admin panel: user status + Google sign-in columns, app settings, admin accounts, announcements, chat feedback",
        [
            "ALTER TABLE users ADD COLUMN status TEXT NOT NULL DEFAULT 'active'",
            "ALTER TABLE users ADD COLUMN status_reason TEXT",
            "ALTER TABLE users ADD COLUMN auth_provider TEXT NOT NULL DEFAULT 'password'",
            "ALTER TABLE users ADD COLUMN google_sub TEXT",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_google_sub ON users (google_sub) WHERE google_sub IS NOT NULL",
            "CREATE INDEX IF NOT EXISTS idx_users_created ON users (created_at)",
            """CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL, updated_by TEXT)""",
            """CREATE TABLE IF NOT EXISTS admin_accounts (
                id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT NOT NULL, password_hash TEXT NOT NULL,
                role TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active', totp_secret TEXT,
                totp_enabled INTEGER NOT NULL DEFAULT 0, token_version INTEGER NOT NULL DEFAULT 0,
                failed_attempts INTEGER NOT NULL DEFAULT 0, locked_until TEXT, last_login_at TEXT,
                created_by TEXT, created_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS announcements (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL, level TEXT NOT NULL,
                audience TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, starts_at TEXT, ends_at TEXT,
                created_by TEXT, created_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS chat_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, rating INTEGER NOT NULL,
                query TEXT, answer TEXT, comment TEXT, language TEXT, created_at TEXT NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_chat_feedback_created ON chat_feedback (created_at)",
            "CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_events (created_at)",
            "CREATE INDEX IF NOT EXISTS idx_chat_created ON chat_history (created_at)",
        ],
        [
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS status VARCHAR(16) NOT NULL DEFAULT 'active'",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS status_reason TEXT",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS auth_provider VARCHAR(16) NOT NULL DEFAULT 'password'",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS google_sub VARCHAR(64)",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_google_sub ON users (google_sub) WHERE google_sub IS NOT NULL",
            "CREATE INDEX IF NOT EXISTS idx_users_created ON users (created_at)",
            """CREATE TABLE IF NOT EXISTS app_settings (
                key VARCHAR(64) PRIMARY KEY, value TEXT NOT NULL, updated_at VARCHAR(40) NOT NULL, updated_by VARCHAR(64))""",
            """CREATE TABLE IF NOT EXISTS admin_accounts (
                id VARCHAR(64) PRIMARY KEY, username VARCHAR(64) UNIQUE NOT NULL, name VARCHAR(255) NOT NULL,
                password_hash VARCHAR(255) NOT NULL, role VARCHAR(16) NOT NULL, status VARCHAR(16) NOT NULL DEFAULT 'active',
                totp_secret VARCHAR(64), totp_enabled INTEGER NOT NULL DEFAULT 0, token_version INTEGER NOT NULL DEFAULT 0,
                failed_attempts INTEGER NOT NULL DEFAULT 0, locked_until VARCHAR(40), last_login_at VARCHAR(40),
                created_by VARCHAR(64), created_at VARCHAR(40) NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS announcements (
                id VARCHAR(64) PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL, level VARCHAR(16) NOT NULL,
                audience VARCHAR(16) NOT NULL, active INTEGER NOT NULL DEFAULT 1, starts_at VARCHAR(40), ends_at VARCHAR(40),
                created_by VARCHAR(64), created_at VARCHAR(40) NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS chat_feedback (
                id SERIAL PRIMARY KEY, user_id VARCHAR(64) NOT NULL, rating INTEGER NOT NULL,
                query TEXT, answer TEXT, comment TEXT, language VARCHAR(8), created_at VARCHAR(40) NOT NULL)""",
            "CREATE INDEX IF NOT EXISTS idx_chat_feedback_created ON chat_feedback (created_at)",
            "CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_events (created_at)",
            "CREATE INDEX IF NOT EXISTS idx_chat_created ON chat_history (created_at)",
        ],
    ),
]

_USER_COLUMNS = ("id, name, email, password_hash, created_at, role, token_version, last_login_at, consent_at, "
                 "status, status_reason, auth_provider, google_sub")


class DatabaseManager:
    def __init__(self, db_url: Optional[str] = None, sqlite_path: Optional[Path] = None):
        self.db_url = db_url or os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
        self.is_postgres = False
        self.sqlite_path = Path(sqlite_path) if sqlite_path else DEFAULT_SQLITE_PATH
        self._pool = None
        self._pool_lock = threading.Lock()
        self._check_engine()

    # ------------------------------------------------------------ connections
    def _check_engine(self):
        if self.db_url and (self.db_url.startswith("postgres://") or self.db_url.startswith("postgresql://")):
            if self.db_url.startswith("postgres://"):
                self.db_url = self.db_url.replace("postgres://", "postgresql://", 1)
            try:
                import psycopg2
                from psycopg2 import pool as pg_pool
                conn = psycopg2.connect(self.db_url, connect_timeout=3)
                conn.close()
                self._pool = pg_pool.ThreadedConnectionPool(
                    int(os.environ.get("DB_POOL_MIN", "1")),
                    int(os.environ.get("DB_POOL_MAX", "10")),
                    self.db_url,
                    connect_timeout=5,
                )
                self.is_postgres = True
                logger.info("Connected to PostgreSQL (pooled).")
                return
            except Exception as e:
                if os.environ.get("ENVIRONMENT", "").lower() in {"production", "staging"}:
                    raise RuntimeError(f"PostgreSQL unavailable in production: {e}") from e
                logger.warning("PostgreSQL connection failed (%s). Falling back to SQLite.", e)

        self.is_postgres = False
        try:
            conn = sqlite3.connect(str(self.sqlite_path), timeout=10)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.close()
        except sqlite3.Error as e:
            logger.warning("Could not enable SQLite WAL mode: %s", e)

    def get_connection(self):
        """Returns ``(conn, placeholder, cursor_factory)``. Callers must ``conn.close()``."""
        if self.is_postgres:
            from psycopg2.extras import RealDictCursor
            raw = self._pool.getconn()
            raw.autocommit = True
            return _PooledConnection(self._pool, raw), "%s", RealDictCursor
        conn = sqlite3.connect(str(self.sqlite_path), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn, "?", None

    def _cursor(self, conn, cursor_factory):
        return conn.cursor(cursor_factory=cursor_factory) if cursor_factory else conn.cursor()

    def _commit(self, conn):
        if not self.is_postgres:
            conn.commit()

    def ping(self) -> bool:
        try:
            conn, _, _ = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.fetchone()
            cur.close()
            conn.close()
            return True
        except Exception as e:
            logger.error("Database ping failed: %s", e)
            return False

    # ------------------------------------------------------------- migrations
    def _sqlite_has_column(self, cursor, table: str, column: str) -> bool:
        cursor.execute(f"PRAGMA table_info({table})")
        return any(row[1] == column for row in cursor.fetchall())

    def init_db(self):
        """Apply pending schema migrations (idempotent)."""
        conn, ph, _ = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version INTEGER PRIMARY KEY, description TEXT, applied_at TEXT NOT NULL)"
            )
            self._commit(conn)
            cursor.execute("SELECT version FROM schema_migrations")
            applied = {int(r[0]) for r in cursor.fetchall()}

            for version, description, sqlite_stmts, pg_stmts in MIGRATIONS:
                if version in applied:
                    continue
                stmts = pg_stmts if self.is_postgres else sqlite_stmts
                for stmt in stmts:
                    if not self.is_postgres and stmt.startswith("ALTER TABLE") and "ADD COLUMN" in stmt:
                        parts = stmt.split()
                        table, column = parts[2], parts[5]
                        if self._sqlite_has_column(cursor, table, column):
                            continue
                    cursor.execute(stmt)
                cursor.execute(
                    f"INSERT INTO schema_migrations (version, description, applied_at) VALUES ({ph}, {ph}, {ph})",
                    (version, description, _utcnow()),
                )
                self._commit(conn)
                logger.info("Applied DB migration %s: %s", version, description)
        finally:
            cursor.close()
            conn.close()

    def schema_version(self) -> int:
        conn, _, _ = self.get_connection()
        cur = conn.cursor()
        try:
            cur.execute("SELECT MAX(version) FROM schema_migrations")
            row = cur.fetchone()
            val = row[0] if not isinstance(row, dict) else list(row.values())[0]
            return int(val or 0)
        finally:
            cur.close()
            conn.close()

    # ---------------------------------------------------------- generic query
    def _fetchone(self, sql: str, params: tuple) -> Optional[Dict[str, Any]]:
        conn, _, cf = self.get_connection()
        cur = self._cursor(conn, cf)
        try:
            cur.execute(sql, params)
            row = cur.fetchone()
            return dict(row) if row else None
        finally:
            cur.close()
            conn.close()

    def _fetchall(self, sql: str, params: tuple = ()) -> list:
        conn, _, cf = self.get_connection()
        cur = self._cursor(conn, cf)
        try:
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]
        finally:
            cur.close()
            conn.close()

    def _execute(self, sql: str, params: tuple) -> int:
        conn, _, _ = self.get_connection()
        cur = conn.cursor()
        try:
            cur.execute(sql, params)
            self._commit(conn)
            return cur.rowcount
        finally:
            cur.close()
            conn.close()

    @property
    def ph(self) -> str:
        return "%s" if self.is_postgres else "?"

    # ------------------------------------------------------------------ users
    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        return self._fetchone(
            f"SELECT {_USER_COLUMNS} FROM users WHERE LOWER(email) = LOWER({self.ph})", (email.strip(),)
        )

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        return self._fetchone(f"SELECT {_USER_COLUMNS} FROM users WHERE id = {self.ph}", (user_id.strip(),))

    def create_user(self, user_id: str, name: str, email: str, password_hash: str,
                    role: str = "student", consent: bool = False, auth_provider: str = "password",
                    google_sub: Optional[str] = None) -> Dict[str, Any]:
        conn, ph, _ = self.get_connection()
        cursor = conn.cursor()
        now = _utcnow()
        try:
            cursor.execute(
                f"INSERT INTO users (id, name, email, password_hash, created_at, role, token_version, consent_at, "
                f"status, auth_provider, google_sub) "
                f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, 0, {ph}, 'active', {ph}, {ph})",
                (user_id, name.strip(), email.strip().lower(), password_hash, now, role, now if consent else None,
                 auth_provider, google_sub),
            )
            cursor.execute(
                f"INSERT INTO student_profiles (user_id, current_step, is_confirmed, updated_at) VALUES ({ph}, 1, 0, {ph})",
                (user_id, now),
            )
            self._commit(conn)
        finally:
            cursor.close()
            conn.close()
        return {"id": user_id, "name": name.strip(), "email": email.strip().lower(),
                "created_at": now, "role": role, "token_version": 0, "status": "active",
                "auth_provider": auth_provider, "google_sub": google_sub}

    def update_password(self, user_id: str, password_hash: str, bump_token_version: bool = True) -> None:
        extra = ", token_version = token_version + 1" if bump_token_version else ""
        self._execute(f"UPDATE users SET password_hash = {self.ph}{extra} WHERE id = {self.ph}", (password_hash, user_id))

    def bump_token_version(self, user_id: str) -> None:
        self._execute(f"UPDATE users SET token_version = token_version + 1 WHERE id = {self.ph}", (user_id,))

    def set_user_role(self, user_id: str, role: str) -> int:
        return self._execute(f"UPDATE users SET role = {self.ph} WHERE id = {self.ph}", (role, user_id))

    def set_user_status(self, user_id: str, status: str, reason: Optional[str] = None) -> int:
        """active | suspended | banned. Changing it also ends every session (token_version bump)."""
        return self._execute(
            f"UPDATE users SET status = {self.ph}, status_reason = {self.ph}, token_version = token_version + 1 "
            f"WHERE id = {self.ph}", (status, (reason or "")[:300] or None, user_id))

    def get_user_by_google_sub(self, google_sub: str) -> Optional[Dict[str, Any]]:
        return self._fetchone(f"SELECT {_USER_COLUMNS} FROM users WHERE google_sub = {self.ph}", (google_sub,))

    def link_google(self, user_id: str, google_sub: str) -> int:
        """Attach a Google account. The provider becomes 'both' when the user also has a password."""
        return self._execute(
            f"UPDATE users SET google_sub = {self.ph}, auth_provider = CASE WHEN auth_provider = 'google' "
            f"THEN 'google' ELSE 'both' END WHERE id = {self.ph}", (google_sub, user_id))

    def touch_last_login(self, user_id: str) -> None:
        self._execute(f"UPDATE users SET last_login_at = {self.ph} WHERE id = {self.ph}", (_utcnow(), user_id))

    def delete_user(self, user_id: str) -> None:
        """Hard-delete a user and all personal data (DPDP right to erasure)."""
        conn, ph, _ = self.get_connection()
        cursor = conn.cursor()
        try:
            for table, col in (
                ("chat_history", "user_id"),
                ("student_profiles", "user_id"),
                ("conversation_sessions", "user_id"),
                ("uploaded_documents", "user_id"),
                ("assessment_attempts", "user_id"),
                ("option_forms", "user_id"),
                ("cap_allotments", "user_id"),
                ("push_tokens", "user_id"),
                ("journey_checklist", "user_id"),
                ("journey_notifications", "user_id"),
                ("family_invites", "student_id"),
                ("family_links", "student_id"),
                ("family_links", "parent_id"),
                ("referral_codes", "user_id"),
                ("referrals", "referred_id"),
                ("counsellor_notes", "student_id"),
                ("whatsapp_links", "user_id"),
                ("whatsapp_link_codes", "user_id"),
                ("chat_feedback", "user_id"),
                ("users", "id"),
            ):
                try:
                    cursor.execute(f"DELETE FROM {table} WHERE {col} = {ph}", (user_id,))
                except Exception as e:  # table may not exist yet (conversation_sessions)
                    logger.debug("delete_user skip %s: %s", table, e)
                    if not self.is_postgres:
                        continue
            self._commit(conn)
        finally:
            cursor.close()
            conn.close()

    def count_users(self) -> int:
        row = self._fetchone("SELECT COUNT(*) AS n FROM users", ())
        return int(row["n"]) if row else 0

    def record_audit_event(self, event: str, user_id: Optional[str] = None,
                           ip: Optional[str] = None, detail: Optional[str] = None) -> None:
        try:
            self._execute(
                f"INSERT INTO audit_events (user_id, event, ip, detail, created_at) "
                f"VALUES ({self.ph}, {self.ph}, {self.ph}, {self.ph}, {self.ph})",
                (user_id, event, ip, (detail or "")[:500], _utcnow()),
            )
        except Exception as e:
            logger.warning("Audit event write failed: %s", e)

    # --------------------------------------------------------------- profiles
    def get_student_profile(self, user_id: str) -> Dict[str, Any]:
        data = self._fetchone(f"SELECT * FROM student_profiles WHERE user_id = {self.ph}", (user_id,))
        if not data:
            return {
                "user_id": user_id,
                "current_step": 1,
                "is_new_profile": True,
                "is_confirmed": False,
                "personal_info": {},
                "academic_info": {},
                "marks_info": {},
                "interests_info": {},
                "aptitude_results": {},
                "stream_recommendation": {},
                "selected_stream": None,
            }

        def _parse(field):
            val = data.get(field)
            if not val:
                return {}
            if isinstance(val, dict):
                return val
            try:
                return json.loads(val)
            except Exception:
                return {}

        return {
            "user_id": data["user_id"],
            "current_step": data.get("current_step", 1),
            "is_confirmed": bool(data.get("is_confirmed", 0)),
            "personal_info": _parse("personal_info"),
            "academic_info": _parse("academic_info"),
            "marks_info": _parse("marks_info"),
            "interests_info": _parse("interests_info"),
            "aptitude_results": _parse("aptitude_results"),
            "stream_recommendation": _parse("stream_recommendation"),
            "selected_stream": data.get("selected_stream"),
            "updated_at": str(data.get("updated_at", "")),
        }

    def upsert_student_profile(self, user_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        conn, ph, cursor_factory = self.get_connection()
        cursor = self._cursor(conn, cursor_factory)
        now = _utcnow()
        try:
            cursor.execute(f"SELECT user_id FROM student_profiles WHERE user_id = {ph}", (user_id,))
            exists = cursor.fetchone()

            def _j(key):
                return json.dumps(data[key]) if data.get(key) is not None else None

            p_info, a_info, m_info = _j("personal_info"), _j("academic_info"), _j("marks_info")
            i_info, apt_info, s_rec = _j("interests_info"), _j("aptitude_results"), _j("stream_recommendation")
            sel_stream = data.get("selected_stream")
            step = data.get("current_step")
            confirmed = 1 if data.get("is_confirmed") else 0

            if not exists:
                cursor.execute(
                    f"""INSERT INTO student_profiles
                    (user_id, personal_info, academic_info, marks_info, interests_info,
                     aptitude_results, stream_recommendation, selected_stream, current_step, is_confirmed, updated_at)
                    VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})""",
                    (user_id, p_info, a_info, m_info, i_info, apt_info, s_rec, sel_stream, step or 1, confirmed, now),
                )
            else:
                updates = [f"updated_at = {ph}"]
                params: List[Any] = [now]
                for col, val in (
                    ("personal_info", p_info), ("academic_info", a_info), ("marks_info", m_info),
                    ("interests_info", i_info), ("aptitude_results", apt_info),
                    ("stream_recommendation", s_rec), ("selected_stream", sel_stream), ("current_step", step),
                ):
                    if val is not None:
                        updates.append(f"{col} = {ph}")
                        params.append(val)
                if data.get("is_confirmed") is not None:
                    updates.append(f"is_confirmed = {ph}")
                    params.append(confirmed)
                params.append(user_id)
                cursor.execute(f"UPDATE student_profiles SET {', '.join(updates)} WHERE user_id = {ph}", tuple(params))
            self._commit(conn)
        finally:
            cursor.close()
            conn.close()
        return {"success": True, "updated_at": now}

    # ------------------------------------------------------------------- chat
    def add_chat_message(self, user_id: str, role: str, content: str, status: Optional[str] = None,
                         matched_college: Optional[str] = None, evidence: Optional[str] = None):
        ph = self.ph
        self._execute(
            f"INSERT INTO chat_history (user_id, role, content, status, matched_college, evidence, created_at) "
            f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
            (user_id, role, content, status, matched_college, evidence, _utcnow()),
        )

    def get_chat_history(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Most recent ``limit`` messages, returned oldest-first."""
        conn, ph, cursor_factory = self.get_connection()
        cursor = self._cursor(conn, cursor_factory)
        try:
            cursor.execute(
                f"""SELECT role, content, status, matched_college, evidence, created_at FROM (
                        SELECT id, role, content, status, matched_college, evidence, created_at
                        FROM chat_history WHERE user_id = {ph} ORDER BY id DESC LIMIT {ph}
                    ) recent ORDER BY id ASC""",
                (user_id, int(limit)),
            )
            rows = cursor.fetchall()
        finally:
            cursor.close()
            conn.close()
        out = []
        for r in rows:
            d = dict(r)
            if d.get("created_at") is not None and not isinstance(d["created_at"], str):
                d["created_at"] = d["created_at"].isoformat()
            out.append(d)
        return out

    # ---------------------------------------------------------- subscriptions
    # Payment and subscription rows hold no personal data beyond the user id. They are kept after
    # account erasure only as long as accounting law requires (see DEPLOYMENT.md), documents are not.
    def create_subscription(self, sub_id: str, user_id: str, plan_id: str, started_at: str, expires_at: str,
                            payment_ref: Optional[str]) -> Dict[str, Any]:
        ph = self.ph
        self._execute(
            f"INSERT INTO subscriptions (id, user_id, plan_id, status, started_at, expires_at, payment_ref, created_at) "
            f"VALUES ({ph}, {ph}, {ph}, 'active', {ph}, {ph}, {ph}, {ph})",
            (sub_id, user_id, plan_id, started_at, expires_at, payment_ref, _utcnow()),
        )
        return self.get_subscription(sub_id)

    def get_subscription(self, sub_id: str) -> Optional[Dict[str, Any]]:
        return self._fetchone(f"SELECT * FROM subscriptions WHERE id = {self.ph}", (sub_id,))

    def get_subscription_by_payment_ref(self, payment_ref: str) -> Optional[Dict[str, Any]]:
        return self._fetchone(f"SELECT * FROM subscriptions WHERE payment_ref = {self.ph}", (payment_ref,))

    def get_active_subscription(self, user_id: str, now_iso: str) -> Optional[Dict[str, Any]]:
        """Latest-expiring active subscription that has not expired at ``now_iso`` (ISO strings sort correctly)."""
        return self._fetchone(
            f"SELECT * FROM subscriptions WHERE user_id = {self.ph} AND status = 'active' AND expires_at > {self.ph} "
            f"ORDER BY expires_at DESC LIMIT 1",
            (user_id, now_iso),
        )

    def list_subscriptions(self, user_id: str) -> List[Dict[str, Any]]:
        return self._fetchall(
            f"SELECT id, plan_id, status, started_at, expires_at, payment_ref, created_at FROM subscriptions "
            f"WHERE user_id = {self.ph} ORDER BY created_at DESC",
            (user_id,),
        )

    def set_subscription_status(self, user_id: str, status: str, only_status: str = "active") -> int:
        return self._execute(
            f"UPDATE subscriptions SET status = {self.ph} WHERE user_id = {self.ph} AND status = {self.ph}",
            (status, user_id, only_status),
        )

    def expire_subscriptions(self, user_id: str, now_iso: str) -> int:
        return self._execute(
            f"UPDATE subscriptions SET status = 'expired' WHERE user_id = {self.ph} AND status = 'active' "
            f"AND expires_at <= {self.ph}",
            (user_id, now_iso),
        )

    def create_payment_order(self, order_id: str, user_id: str, plan_id: str, amount_paise: int,
                             currency: str, provider: str) -> None:
        ph = self.ph
        self._execute(
            f"INSERT INTO payment_orders (order_id, user_id, plan_id, amount_paise, currency, provider, status, created_at) "
            f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, 'created', {ph})",
            (order_id, user_id, plan_id, int(amount_paise), currency, provider, _utcnow()),
        )

    def get_payment_order(self, order_id: str) -> Optional[Dict[str, Any]]:
        return self._fetchone(f"SELECT * FROM payment_orders WHERE order_id = {self.ph}", (order_id,))

    def mark_payment_order_paid(self, order_id: str, payment_ref: str) -> int:
        """Atomically move an order from created -> paid. Returns 0 if it was already used (replay)."""
        return self._execute(
            f"UPDATE payment_orders SET status = 'paid', payment_ref = {self.ph}, paid_at = {self.ph} "
            f"WHERE order_id = {self.ph} AND status = 'created'",
            (payment_ref, _utcnow(), order_id),
        )

    # ------------------------------------------------------- uploaded documents
    def save_document(self, doc: Dict[str, Any]) -> None:
        ph = self.ph
        self._execute(
            f"INSERT INTO uploaded_documents (doc_id, user_id, filename, page_count, doc_type, summary, pages, facts, "
            f"char_count, created_at) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
            (doc["doc_id"], doc["user_id"], doc["filename"], int(doc["page_count"]), doc.get("doc_type"),
             doc.get("summary"), json.dumps(doc["pages"], ensure_ascii=False),
             json.dumps(doc.get("facts") or {}, ensure_ascii=False), int(doc.get("char_count") or 0), _utcnow()),
        )

    def get_document(self, doc_id: str) -> Optional[Dict[str, Any]]:
        row = self._fetchone(f"SELECT * FROM uploaded_documents WHERE doc_id = {self.ph}", (doc_id,))
        if not row:
            return None
        for key, default in (("pages", []), ("facts", {})):
            try:
                row[key] = json.loads(row.get(key) or "null") or default
            except (TypeError, ValueError):
                row[key] = default
        return row

    def list_documents(self, user_id: str) -> List[Dict[str, Any]]:
        return self._fetchall(
            f"SELECT doc_id, filename, page_count, doc_type, summary, char_count, created_at FROM uploaded_documents "
            f"WHERE user_id = {self.ph} ORDER BY created_at DESC",
            (user_id,),
        )

    def delete_document(self, doc_id: str, user_id: str) -> int:
        return self._execute(
            f"DELETE FROM uploaded_documents WHERE doc_id = {self.ph} AND user_id = {self.ph}", (doc_id, user_id)
        )

    # ------------------------------------------------------- assessments
    def save_assessment(self, attempt: Dict[str, Any]) -> None:
        ph = self.ph
        self._execute(
            f"INSERT INTO assessment_attempts (id, user_id, kind, score, max_score, result, created_at) "
            f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
            (attempt["id"], attempt["user_id"], attempt["kind"], attempt.get("score"), attempt.get("max_score"),
             json.dumps(attempt.get("result") or {}, ensure_ascii=False), _utcnow()),
        )

    def list_assessments(self, user_id: str, kind: Optional[str] = None, limit: int = 20) -> List[Dict[str, Any]]:
        sql = f"SELECT * FROM assessment_attempts WHERE user_id = {self.ph}"
        params: tuple = (user_id,)
        if kind:
            sql += f" AND kind = {self.ph}"
            params += (kind,)
        sql += f" ORDER BY created_at DESC LIMIT {int(max(1, min(limit, 1000)))}"
        rows = self._fetchall(sql, params)
        for row in rows:
            try:
                row["result"] = json.loads(row.get("result") or "{}")
            except (TypeError, ValueError):
                row["result"] = {}
        return rows

    def _safe_rows(self, sql: str, *params: Any) -> list:
        try:
            return self._fetchall(sql.format(ph=self.ph), tuple(params))
        except Exception as e:  # table missing on a not-yet-migrated database
            logger.debug("export skip: %s", e)
            return []

    def export_user_data(self, user_id: str) -> Dict[str, Any]:
        """Everything stored about a user (DPDP data-portability request)."""
        user = self.get_user_by_id(user_id) or {}
        user.pop("password_hash", None)
        for k, v in list(user.items()):
            if v is not None and not isinstance(v, (str, int, float, bool)):
                user[k] = str(v)
        return {
            "user": user,
            "profile": self.get_student_profile(user_id),
            "chat_history": self.get_chat_history(user_id, limit=100_000),
            "subscriptions": self.list_subscriptions(user_id),
            "uploaded_documents": self.list_documents(user_id),
            "assessments": self.list_assessments(user_id, limit=1000),
            "option_form": self._safe_rows("SELECT choices, updated_at FROM option_forms WHERE user_id = {ph}", user_id),
            "cap_allotments": self._safe_rows("SELECT cap_round, payload, advice, created_at FROM cap_allotments WHERE user_id = {ph}", user_id),
            "family_links": self._safe_rows("SELECT parent_id, student_id, created_at FROM family_links WHERE parent_id = {ph} OR student_id = {ph}", user_id, user_id),
            "referrals": self._safe_rows("SELECT referred_id, referrer_id, status, created_at FROM referrals WHERE referrer_id = {ph} OR referred_id = {ph}", user_id, user_id),
            "counsellor_notes": self._safe_rows("SELECT note, created_at FROM counsellor_notes WHERE student_id = {ph} AND shared = 1", user_id),
            "whatsapp": self._safe_rows("SELECT phone, linked_at FROM whatsapp_links WHERE user_id = {ph}", user_id),
            "chat_feedback": self._safe_rows("SELECT rating, query, comment, created_at FROM chat_feedback WHERE user_id = {ph}", user_id),
            "exported_at": _utcnow(),
        }


# Singleton instance
db_manager = DatabaseManager()
db_manager.init_db()

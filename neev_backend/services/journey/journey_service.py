"""Official-source-driven admission journey.

Principles
  * Events come only from official sources (allow-listed domains). Nothing is invented: if a notice carries no
    date, the event has no date and the UI says so.
  * Each event records source URL, when it was last verified, and its revision history. A change in dates/status
    creates a new revision and ONE deduplicated notification per user per revision.
  * The public event feed is separate from a student's personal checklist progress.
  * The service never claims "real time": it reports the age of the last successful verification.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

ALLOWED_SOURCE_SUFFIXES = ("mahacet.org", "dtemaharashtra.gov.in", "maharashtra.gov.in")
EVENT_TYPES = ("registration", "document_verification", "merit_list", "option_form", "allotment",
               "reporting", "grievance", "other")
STATUSES = ("scheduled", "ongoing", "completed", "revised", "cancelled")
STALE_AFTER = timedelta(hours=48)
MIN_REFRESH_INTERVAL = timedelta(hours=6)

_TYPE_KEYWORDS = [
    ("registration", ("registration", "register")),
    ("document_verification", ("document verification", "e-scrutiny", "scrutiny", "facilitation cent")),
    ("merit_list", ("merit list",)),
    ("option_form", ("option form", "choice filling", "preference")),
    ("allotment", ("allotment", "allocation")),
    ("reporting", ("reporting", "report to", "admission confirmation")),
    ("grievance", ("grievance", "objection")),
]
_DATE_RE = re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](20\d{2})\b")


class JourneyError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse(ts: Optional[str]) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(ts) if ts else None
    except ValueError:
        return None


def is_official_url(url: str) -> bool:
    try:
        u = urlparse(url)
    except Exception:
        return False
    host = (u.hostname or "").lower()
    return u.scheme == "https" and any(host == d or host.endswith("." + d) for d in ALLOWED_SOURCE_SUFFIXES)


def classify_type(title: str) -> str:
    t = (title or "").lower()
    for etype, kws in _TYPE_KEYWORDS:
        if any(k in t for k in kws):
            return etype
    return "other"


def extract_dates(text: str) -> List[str]:
    """ISO dates literally present in the text. Impossible dates are dropped; nothing is inferred."""
    out: List[str] = []
    for d, m, y in _DATE_RE.findall(text or ""):
        try:
            out.append(datetime(int(y), int(m), int(d)).date().isoformat())
        except ValueError:
            continue
    return sorted(set(out))


def make_event_id(cycle_year: str, event_type: str, title: str) -> str:
    key = f"{cycle_year}|{event_type}|{re.sub(r'[^a-z0-9]+', ' ', (title or '').lower()).strip()}"
    return "EV-" + hashlib.sha1(key.encode()).hexdigest()[:16]


def _content_hash(ev: Dict[str, Any]) -> str:
    keys = ("description", "source_url", "scheduled_start", "scheduled_end", "actual_date", "status")
    return hashlib.sha256(json.dumps({k: ev.get(k) for k in keys}, sort_keys=True).encode()).hexdigest()


class JourneyService:
    def __init__(self, db, push=None):
        self.db = db
        self.ph = db.ph
        self._push = push

    @property
    def push(self):
        if self._push is None:
            from neev_backend.services.alerts.push_service import PushService
            self._push = PushService(self.db)
        return self._push

    # ------------------------------------------------------------------ events
    def upsert_event(self, *, cycle_year: str, title: str, source_url: str, event_type: Optional[str] = None,
                     description: str = "", scheduled_start: Optional[str] = None, scheduled_end: Optional[str] = None,
                     actual_date: Optional[str] = None, status: str = "scheduled") -> Dict[str, Any]:
        if not is_official_url(source_url):
            raise JourneyError("source_url must be an https URL on an official domain "
                               f"({', '.join(ALLOWED_SOURCE_SUFFIXES)}).")
        etype = event_type or classify_type(title)
        if etype not in EVENT_TYPES:
            raise JourneyError(f"event_type must be one of {EVENT_TYPES}")
        if status not in STATUSES:
            raise JourneyError(f"status must be one of {STATUSES}")
        for d in (scheduled_start, scheduled_end, actual_date):
            if d and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
                raise JourneyError("dates must be ISO YYYY-MM-DD")
        ev = {"cycle_year": cycle_year, "event_type": etype, "title": title.strip()[:300],
              "description": (description or "")[:2000], "source_url": source_url,
              "scheduled_start": scheduled_start, "scheduled_end": scheduled_end, "actual_date": actual_date,
              "status": status}
        ev["event_id"] = make_event_id(cycle_year, etype, title)
        ev["content_hash"] = _content_hash(ev)
        now, ph = _now(), self.ph
        existing = self.db._fetchone(f"SELECT * FROM journey_events WHERE event_id = {ph}", (ev["event_id"],))
        if not existing:
            self.db._execute(
                f"INSERT INTO journey_events (event_id, cycle_year, event_type, title, description, source_url, "
                f"scheduled_start, scheduled_end, actual_date, status, content_hash, revision, first_seen_at, "
                f"last_verified_at, last_changed_at) VALUES ({', '.join([ph] * 15)})",
                (ev["event_id"], cycle_year, etype, ev["title"], ev["description"], source_url, scheduled_start,
                 scheduled_end, actual_date, status, ev["content_hash"], 1, now, now, now))
            self._snapshot(ev["event_id"], 1, ev, now)
            when = scheduled_start or scheduled_end or actual_date
            if not when or when >= now[:10]:  # announce upcoming events, not back-filled history
                self._notify_all(ev["event_id"], "event_new", f"New: {ev['title']}", f"{ev['event_id']}:new")
            return {"event_id": ev["event_id"], "change": "created", "revision": 1}
        if existing["content_hash"] == ev["content_hash"]:  # unchanged -> just refresh the verification time
            self.db._execute(f"UPDATE journey_events SET last_verified_at = {ph} WHERE event_id = {ph}",
                             (now, ev["event_id"]))
            return {"event_id": ev["event_id"], "change": "unchanged", "revision": existing["revision"]}
        rev = int(existing["revision"]) + 1
        new_status = "revised" if status == "scheduled" else status
        self.db._execute(
            f"UPDATE journey_events SET description={ph}, source_url={ph}, scheduled_start={ph}, scheduled_end={ph}, "
            f"actual_date={ph}, status={ph}, content_hash={ph}, revision={ph}, last_verified_at={ph}, "
            f"last_changed_at={ph} WHERE event_id={ph}",
            (ev["description"], source_url, scheduled_start, scheduled_end, actual_date, new_status,
             ev["content_hash"], rev, now, now, ev["event_id"]))
        self._snapshot(ev["event_id"], rev, {**ev, "status": new_status}, now)
        self._notify_followers(ev["event_id"], rev, f"Updated: {ev['title']}")
        return {"event_id": ev["event_id"], "change": "revised", "revision": rev}

    def _snapshot(self, event_id: str, revision: int, ev: Dict[str, Any], now: str) -> None:
        keep = {k: ev.get(k) for k in ("title", "description", "source_url", "scheduled_start", "scheduled_end",
                                       "actual_date", "status")}
        self.db._execute(
            f"INSERT INTO journey_event_revisions (event_id, revision, snapshot, changed_at) "
            f"VALUES ({self.ph}, {self.ph}, {self.ph}, {self.ph})", (event_id, revision, json.dumps(keep), now))

    def revisions(self, event_id: str) -> List[Dict[str, Any]]:
        rows = self.db._fetchall(f"SELECT revision, snapshot, changed_at FROM journey_event_revisions "
                                 f"WHERE event_id = {self.ph} ORDER BY revision", (event_id,))
        return [{"revision": r["revision"], "changed_at": r["changed_at"], **json.loads(r["snapshot"])} for r in rows]

    def list_events(self, cycle_year: Optional[str] = None) -> Dict[str, Any]:
        ph = self.ph
        rows = (self.db._fetchall(f"SELECT * FROM journey_events WHERE cycle_year = {ph} "
                                  f"ORDER BY COALESCE(scheduled_start, '9999'), title", (cycle_year,))
                if cycle_year else
                self.db._fetchall("SELECT * FROM journey_events ORDER BY cycle_year DESC, "
                                  "COALESCE(scheduled_start, '9999'), title"))
        last = self.db._fetchone("SELECT * FROM journey_refresh_log ORDER BY id DESC LIMIT 1", ())
        last_ok = self.db._fetchone("SELECT checked_at FROM journey_refresh_log WHERE outcome = 'ok' "
                                    "ORDER BY id DESC LIMIT 1", ())
        newest = max((r["last_verified_at"] for r in rows), default=None)
        verified_at = max([t for t in (last_ok and last_ok["checked_at"], newest) if t], default=None)
        age = (datetime.now(timezone.utc) - _parse(verified_at)) if _parse(verified_at) else None
        if not rows:
            state, msg = "no_events", "No official events have been verified yet. Check the official CAP portal."
        elif age is None or age > STALE_AFTER:
            state = "stale"
            msg = (f"Unable to verify recent changes. Last verified {verified_at or 'never'}. "
                   "Confirm dates on the official portal.")
        else:
            state, msg = "verified", f"Last verified {verified_at} from official sources."
        if last and last["outcome"] != "ok" and state == "verified":
            state, msg = "stale", f"Last refresh attempt failed ({last['outcome']}). Showing data last verified {verified_at}."
        today = datetime.now(timezone.utc).date().isoformat()
        events = []
        for r in rows:
            e = {k: r[k] for k in ("event_id", "cycle_year", "event_type", "title", "description", "source_url",
                                   "scheduled_start", "scheduled_end", "actual_date", "status", "revision",
                                   "last_verified_at", "last_changed_at")}
            e["date_known"] = bool(e["scheduled_start"] or e["actual_date"])
            start, end = e["scheduled_start"], e["scheduled_end"] or e["scheduled_start"]
            if e["status"] in ("scheduled", "revised") and start and end:
                e["timing"] = "upcoming" if today < start else ("ongoing" if today <= end else "past")
            else:
                e["timing"] = "unknown"
            events.append(e)
        return {"events": events, "verification": {"state": state, "message": msg, "last_verified_at": verified_at},
                "source_policy": "Official sources only. Dates are shown exactly as published; never estimated."}

    # ------------------------------------------------------------------ refresh
    def log_refresh(self, source_url: str, outcome: str, detail: str = "") -> None:
        self.db._execute(
            f"INSERT INTO journey_refresh_log (source_url, checked_at, outcome, detail) "
            f"VALUES ({self.ph}, {self.ph}, {self.ph}, {self.ph})", (source_url, _now(), outcome, detail[:500]))

    def refresh_due(self) -> bool:
        last = self.db._fetchone("SELECT checked_at FROM journey_refresh_log ORDER BY id DESC LIMIT 1", ())
        t = _parse(last["checked_at"]) if last else None
        return t is None or datetime.now(timezone.utc) - t >= MIN_REFRESH_INTERVAL

    def ingest_notices(self, notices: List[Dict[str, Any]], cycle_year: str) -> Dict[str, int]:
        """notices: [{title, url, text}] already fetched from an official page. Dates are taken only if literally
        present in the notice text; a range uses first/last dates found."""
        counts = {"created": 0, "revised": 0, "unchanged": 0, "skipped": 0}
        for n in notices:
            title, url = (n.get("title") or "").strip(), n.get("url") or ""
            if not title or classify_type(title) == "other" or not is_official_url(url):
                counts["skipped"] += 1
                continue
            dates = extract_dates(f"{title} {n.get('text') or ''}")
            res = self.upsert_event(cycle_year=cycle_year, title=title, source_url=url,
                                    description=(n.get("text") or "")[:500],
                                    scheduled_start=dates[0] if dates else None,
                                    scheduled_end=dates[-1] if len(dates) > 1 else None)
            counts[res["change"]] += 1
        return counts

    # --------------------------------------------------- personal checklist
    def get_checklist(self, user_id: str) -> Dict[str, bool]:
        rows = self.db._fetchall(f"SELECT item_key, done FROM journey_checklist WHERE user_id = {self.ph}", (user_id,))
        return {r["item_key"]: bool(r["done"]) for r in rows}

    def set_checklist_item(self, user_id: str, item_key: str, done: bool) -> None:
        if not re.fullmatch(r"[a-z0-9_\-]{1,64}", item_key or ""):
            raise JourneyError("invalid checklist item key")
        ph = self.ph
        updated = self.db._execute(f"UPDATE journey_checklist SET done={ph}, updated_at={ph} WHERE user_id={ph} AND item_key={ph}",
                                   (1 if done else 0, _now(), user_id, item_key))
        if not updated:
            self.db._execute(f"INSERT INTO journey_checklist (user_id, item_key, done, updated_at) "
                             f"VALUES ({ph}, {ph}, {ph}, {ph})", (user_id, item_key, 1 if done else 0, _now()))

    # ------------------------------------------------------------ notifications
    def _notify_followers(self, event_id: str, revision: int, message: str) -> None:
        """One row per (user, event, revision). The UNIQUE dedupe_key makes re-runs and retries idempotent."""
        self._notify_all(event_id, "event_revised", message, f"{event_id}:r{revision}")

    def _notify_all(self, event_id: str, kind: str, message: str, dedupe_suffix: str) -> int:
        users = self.db._fetchall("SELECT DISTINCT user_id FROM student_profiles", ())
        fresh = [u["user_id"] for u in users
                 if self.notify(u["user_id"], event_id, kind, message, f"{u['user_id']}:{dedupe_suffix}", push=False)]
        if fresh:
            self.push.send(fresh, "Neev AI · CAP update", message, {"event_id": event_id, "kind": kind})
        return len(fresh)

    def notify(self, user_id: str, event_id: str, kind: str, message: str, dedupe_key: str, push: bool = True) -> bool:
        try:
            self.db._execute(
                f"INSERT INTO journey_notifications (user_id, event_id, kind, message, dedupe_key, created_at) "
                f"VALUES ({self.ph}, {self.ph}, {self.ph}, {self.ph}, {self.ph}, {self.ph})",
                (user_id, event_id, kind, message[:300], dedupe_key, _now()))
        except Exception:  # unique violation => already notified
            return False
        if push:
            self.push.send([user_id], "Neev AI", message, {"event_id": event_id, "kind": kind})
        return True

    def send_deadline_reminders(self, today: Optional[str] = None, days_ahead: int = 2) -> int:
        """Remind everyone about CAP events starting or closing within `days_ahead` days (once per event and date)."""
        from datetime import date, timedelta
        start = date.fromisoformat(today) if today else datetime.now(timezone.utc).date()
        end = (start + timedelta(days=days_ahead)).isoformat()
        first = start.isoformat()
        ph = self.ph
        rows = self.db._fetchall(
            f"SELECT event_id, title, scheduled_start, scheduled_end FROM journey_events WHERE status NOT IN ('cancelled', 'completed') "
            f"AND ((scheduled_end >= {ph} AND scheduled_end <= {ph}) OR (scheduled_start >= {ph} AND scheduled_start <= {ph}))",
            (first, end, first, end))
        sent = 0
        for r in rows:
            closing = r.get("scheduled_end") and first <= r["scheduled_end"] <= end
            when = r["scheduled_end"] if closing else r["scheduled_start"]
            prefix = "Closes" if closing else "Starts"
            sent += self._notify_all(r["event_id"], "deadline", f"{prefix} {when}: {r['title']}", f"{r['event_id']}:remind:{when}")
        return sent

    def notifications(self, user_id: str, unread_only: bool = False) -> List[Dict[str, Any]]:
        extra = " AND read_at IS NULL" if unread_only else ""
        return self.db._fetchall(
            f"SELECT id, event_id, kind, message, created_at, read_at FROM journey_notifications "
            f"WHERE user_id = {self.ph}{extra} ORDER BY id DESC LIMIT 50", (user_id,))

    def mark_read(self, user_id: str, notif_id: int) -> None:
        self.db._execute(f"UPDATE journey_notifications SET read_at = {self.ph} WHERE id = {self.ph} AND user_id = {self.ph}",
                         (_now(), notif_id, user_id))

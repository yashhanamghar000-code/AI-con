"""Journey: official-source events, honest timestamps, dedupe, revisions, checklist separation, notifications."""
import sys
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from admiro_backend.container import container  # noqa: E402
from admiro_backend.services.journey.journey_service import (  # noqa: E402
    JourneyError, JourneyService, classify_type, extract_dates, is_official_url)
from scripts import journey_refresh  # noqa: E402

URL = "https://cetcell.mahacet.org/notice-1"


def fresh_year():
    # Unique per test: the test database keeps data between runs, so a small pool of years would collide.
    return f"2099-{uuid.uuid4().hex[:12]}"


class Pure(unittest.TestCase):
    def test_official_url_allowlist(self):
        self.assertTrue(is_official_url("https://cetcell.mahacet.org/x"))
        self.assertTrue(is_official_url("https://fe2026.mahacet.org/"))
        self.assertFalse(is_official_url("http://cetcell.mahacet.org/"))
        self.assertFalse(is_official_url("https://mahacet.org.evil.com/"))
        self.assertFalse(is_official_url("https://example.com/"))

    def test_dates_only_when_present(self):
        self.assertEqual(extract_dates("Option form 12-06-2026 to 15/06/2026"), ["2026-06-12", "2026-06-15"])
        self.assertEqual(extract_dates("Option form dates will be announced"), [])
        self.assertEqual(extract_dates("31-02-2026"), [])

    def test_classify(self):
        self.assertEqual(classify_type("Revised schedule for Option Form"), "option_form")
        self.assertEqual(classify_type("Provisional merit list"), "merit_list")
        self.assertEqual(classify_type("Holiday notice"), "other")


class Service(unittest.TestCase):
    def setUp(self):
        self.svc = JourneyService(container.db_manager)
        self.year = fresh_year()

    def test_rejects_non_official_source(self):
        with self.assertRaises(JourneyError):
            self.svc.upsert_event(cycle_year=self.year, title="Option form round 1", source_url="https://example.com/x")

    def test_create_dedupe_and_revision(self):
        a = self.svc.upsert_event(cycle_year=self.year, title="CAP Round 1 Option Form", source_url=URL,
                                  scheduled_start="2026-06-12")
        self.assertEqual(a["change"], "created")
        b = self.svc.upsert_event(cycle_year=self.year, title="CAP Round 1 Option Form", source_url=URL,
                                  scheduled_start="2026-06-12")
        self.assertEqual((b["change"], b["event_id"]), ("unchanged", a["event_id"]))
        c = self.svc.upsert_event(cycle_year=self.year, title="CAP Round 1 Option Form", source_url=URL,
                                  scheduled_start="2026-06-14")
        self.assertEqual((c["change"], c["revision"]), ("revised", 2))
        revs = self.svc.revisions(a["event_id"])
        self.assertEqual([r["scheduled_start"] for r in revs], ["2026-06-12", "2026-06-14"])
        ev = self.svc.list_events(self.year)["events"]
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["status"], "revised")

    def test_undated_event_is_not_given_a_date(self):
        self.svc.upsert_event(cycle_year=self.year, title="Provisional merit list", source_url=URL)
        e = self.svc.list_events(self.year)["events"][0]
        self.assertFalse(e["date_known"])
        self.assertIsNone(e["scheduled_start"])
        self.assertEqual(e["timing"], "unknown")

    def test_verification_state_and_timestamps(self):
        empty = self.svc.list_events(self.year)
        self.assertEqual(empty["verification"]["state"], "no_events")
        self.svc.upsert_event(cycle_year=self.year, title="Document verification schedule", source_url=URL)
        fresh = self.svc.list_events(self.year)
        self.assertEqual(fresh["verification"]["state"], "verified")
        self.assertIsNotNone(fresh["events"][0]["last_verified_at"])

    def test_stale_when_not_recently_verified(self):
        r = self.svc.upsert_event(cycle_year=self.year, title="Allotment round 1 result", source_url=URL)
        old = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat(timespec="seconds")
        container.db_manager._execute(f"UPDATE journey_events SET last_verified_at = {container.db_manager.ph} "
                                      f"WHERE event_id = {container.db_manager.ph}", (old, r["event_id"]))
        container.db_manager._execute("DELETE FROM journey_refresh_log", ())
        v = self.svc.list_events(self.year)["verification"]
        self.assertEqual(v["state"], "stale")
        self.assertIn("Unable to verify", v["message"])

    def test_checklist_separate_per_user(self):
        u1, u2 = f"u-{uuid.uuid4().hex[:8]}", f"u-{uuid.uuid4().hex[:8]}"
        self.svc.set_checklist_item(u1, "docs_ready", True)
        self.assertEqual(self.svc.get_checklist(u1), {"docs_ready": True})
        self.assertEqual(self.svc.get_checklist(u2), {})
        self.svc.set_checklist_item(u1, "docs_ready", False)
        self.assertEqual(self.svc.get_checklist(u1), {"docs_ready": False})
        with self.assertRaises(JourneyError):
            self.svc.set_checklist_item(u1, "bad key!", True)

    def test_notifications_deduped(self):
        u = f"u-{uuid.uuid4().hex[:8]}"
        self.assertTrue(self.svc.notify(u, "EV-x", "event_revised", "Updated", f"{u}:EV-x:r2"))
        self.assertFalse(self.svc.notify(u, "EV-x", "event_revised", "Updated", f"{u}:EV-x:r2"))
        self.assertEqual(len(self.svc.notifications(u)), 1)
        other = f"u-{uuid.uuid4().hex[:8]}"
        self.assertEqual(self.svc.notifications(other), [])


class Refresh(unittest.TestCase):
    def setUp(self):
        self.svc = JourneyService(container.db_manager)
        self.year = fresh_year()
        container.db_manager._execute("DELETE FROM journey_refresh_log", ())

    PAGE = ('<a href="/n/1">Option Form for CAP Round I from 12-06-2026 to 15-06-2026</a>'
            '<a href="/n/2">Provisional Merit List</a><a href="/n/3">Contact us today please</a>')

    def fetch_ok(self, url):
        return "User-agent: *\nAllow: /" if url.endswith("robots.txt") else self.PAGE

    def test_ingests_only_cap_notices_with_literal_dates(self):
        out = journey_refresh.refresh(self.svc, self.year, fetch=self.fetch_ok, force=True)
        self.assertEqual(out["outcome"], "ok")
        events = {e["event_type"]: e for e in self.svc.list_events(self.year)["events"]}
        self.assertEqual(events["option_form"]["scheduled_start"], "2026-06-12")
        self.assertEqual(events["option_form"]["scheduled_end"], "2026-06-15")
        self.assertIsNone(events["merit_list"]["scheduled_start"])
        self.assertNotIn("other", events)

    def test_failure_leaves_events_untouched_and_is_logged(self):
        journey_refresh.refresh(self.svc, self.year, fetch=self.fetch_ok, force=True)

        def boom(url):
            raise TimeoutError("down")
        out = journey_refresh.refresh(self.svc, self.year, fetch=boom, force=True)
        self.assertEqual(out["outcome"], "fetch_failed")
        self.assertEqual(len(self.svc.list_events(self.year)["events"]), 2)
        v = self.svc.list_events(self.year)["verification"]
        self.assertEqual(v["state"], "stale")

    def test_rate_limited_and_robots(self):
        journey_refresh.refresh(self.svc, self.year, fetch=self.fetch_ok, force=True)
        self.assertEqual(journey_refresh.refresh(self.svc, self.year, fetch=self.fetch_ok)["outcome"], "skipped")
        container.db_manager._execute("DELETE FROM journey_refresh_log", ())
        deny = lambda u: "User-agent: *\nDisallow: /" if u.endswith("robots.txt") else self.PAGE  # noqa: E731
        self.assertEqual(journey_refresh.refresh(self.svc, self.year, fetch=deny, force=True)["outcome"], "blocked_by_robots")

    def test_non_official_url_refused(self):
        with self.assertRaises(ValueError):
            journey_refresh.refresh(self.svc, self.year, url="https://example.com/", fetch=self.fetch_ok, force=True)


if __name__ == "__main__":
    unittest.main()

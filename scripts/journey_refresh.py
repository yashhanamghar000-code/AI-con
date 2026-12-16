#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Low-frequency refresh of official CAP notices into journey_events.

  python scripts/journey_refresh.py --year 2026-27 [--url https://cetcell.mahacet.org/] [--force]

Compliance: honours robots.txt, identifies itself, one request per run (+robots), at most once per
MIN_REFRESH_INTERVAL, 10s timeout, no login/captcha/session bypass. If the page cannot be fetched or parsed the
events are left untouched and the failure is logged, so the UI shows "unable to verify" instead of stale certainty.
There is no public CET Cell API; HTML anchors are the only machine-readable surface, so only notices whose
title/anchor text names a CAP step are ingested, and dates are used only when literally present in that text.
"""
import argparse
import html
import re
import sys
import urllib.request
import urllib.robotparser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from admiro_backend.services.journey.journey_service import JourneyService, is_official_url  # noqa: E402

DEFAULT_URL = "https://cetcell.mahacet.org/"
USER_AGENT = "Admiro-JourneyBot/1.0 (+student information service; low frequency; honours robots.txt)"
_ANCHOR = re.compile(r"<a\s[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.I | re.S)


def parse_notices(page_html: str, base_url: str):
    out = []
    for href, inner in _ANCHOR.findall(page_html or ""):
        text = html.unescape(re.sub(r"<[^>]+>", " ", inner))
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) < 8:
            continue
        out.append({"title": text[:300], "url": urljoin(base_url, href), "text": text})
    return out


def _default_fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=10) as r:  # noqa: S310 - https + allow-listed domain checked by caller
        return r.read(2_000_000).decode("utf-8", "replace")


def _robots_ok(url: str, fetch) -> bool:
    p = urlparse(url)
    rp = urllib.robotparser.RobotFileParser()
    try:
        rp.parse(fetch(f"{p.scheme}://{p.netloc}/robots.txt").splitlines())
    except Exception:
        return True  # no readable robots.txt => no stated restriction
    return rp.can_fetch(USER_AGENT, url)


def refresh(service: JourneyService, cycle_year: str, url: str = DEFAULT_URL, force: bool = False, fetch=None) -> dict:
    fetch = fetch or _default_fetch
    if not is_official_url(url):
        raise ValueError("refresh URL must be an official https domain")
    if not force and not service.refresh_due():
        return {"outcome": "skipped", "detail": "refreshed recently"}
    try:
        if not _robots_ok(url, fetch):
            service.log_refresh(url, "blocked_by_robots", "robots.txt disallows")
            return {"outcome": "blocked_by_robots"}
        notices = parse_notices(fetch(url), url)
        counts = service.ingest_notices(notices, cycle_year)
        service.log_refresh(url, "ok", str(counts))
        return {"outcome": "ok", **counts}
    except Exception as exc:  # network error, TLS, parse failure: leave data untouched
        service.log_refresh(url, "fetch_failed", f"{type(exc).__name__}: {exc}")
        return {"outcome": "fetch_failed", "detail": str(exc)[:200]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", required=True, help="Admission cycle, e.g. 2026-27")
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    from admiro_backend.container import container
    print(refresh(JourneyService(container.db_manager), a.year, a.url, a.force))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

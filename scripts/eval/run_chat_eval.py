# -*- coding: utf-8 -*-
"""Score the chatbot on the test set (tests/golden/chat_questions.json).

Every question is asked through the real /api/chat route (in-process by default, or a running server
with --url). Each answer is checked for:
  value      the right cutoff / fee is in the answer (or "not available" when there is no record)
  language   Marathi / Hindi answers are in Devanagari
  sourced    every decimal number in the answer exists in the response's own evidence / data
  complete   the answer was not cut short by the length limit
  fast       answered within the time limit (default 8 s)

    python scripts/eval/run_chat_eval.py                    # writes eval/chat/latest.{json,md}
    python scripts/eval/run_chat_eval.py --name baseline    # writes eval/chat/baseline.{json,md}
    python scripts/eval/run_chat_eval.py --kind single_cutoff --lang mr --limit 10
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden" / "chat_questions.json"
OUT_DIR = ROOT / "eval" / "chat"
_DEV = re.compile(r"[ऀ-ॿ]")
_DEC = re.compile(r"(?<![\d.])(\d{1,3}\.\d{1,7})(?![\d.])")
_MONEY = re.compile(r"(?:₹|Rs\.?|INR)\s*([\d,]{5,})")
CITY_ALIASES = {"Mumbai": ("mumbai", "bandra", "andheri", "matunga", "chembur", "vile parle", "powai", "borivali", "kurla"),
                "Nashik": ("nashik", "nasik"), "Pune": ("pune",), "Nagpur": ("nagpur",), "Kolhapur": ("kolhapur",),
                "Amravati": ("amravati",)}


# ----------------------------------------------------------------------------- client
class Client:
    """Chat client: in-process FastAPI TestClient, or HTTP against --url."""

    def __init__(self, url: Optional[str] = None):
        self.url = url.rstrip("/") if url else None
        if self.url:
            import httpx
            self._c = httpx.Client(base_url=self.url, timeout=120)
        else:
            os.environ.setdefault("ENVIRONMENT", "test")
            os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
            os.environ.setdefault("CHAT_CACHE_TTL_SECONDS", "0")
            for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "agents")):
                if p not in sys.path:
                    sys.path.insert(0, p)
            from fastapi.testclient import TestClient
            import scripts.api_server as api
            from admiro_backend.config.settings import settings
            settings.RATE_LIMIT_ENABLED = False
            settings.CHAT_CACHE_TTL_SECONDS = 0
            self._c = TestClient(api.app)
        self.headers: Dict[str, str] = {}

    def post(self, path: str, body: Dict[str, Any]) -> Any:
        r = self._c.post(path, json=body, headers=self.headers)
        return r

    def login_subscribed(self) -> None:
        r = self.post("/api/auth/register", {"name": "Eval Student", "email": f"eval_{uuid.uuid4().hex[:12]}@example.com",
                                             "password": "Passw0rd123"}).json()
        self.headers = {"Authorization": f"Bearer {r['token']}"}
        self.user = r["user"]
        co = self.post("/api/subscription/checkout", {"plan_id": "cap_season"}).json()
        self.post("/api/subscription/activate", {"order_id": co["checkout"]["order_id"]})

    def chat(self, query: str, lang: str, session_id: str) -> Tuple[int, Dict[str, Any], float]:
        t = time.perf_counter()
        r = self.post("/api/chat", {"query": query, "language": lang, "session_id": session_id})
        dt = time.perf_counter() - t
        try:
            body = r.json()
        except ValueError:
            body = {}
        return r.status_code, body, dt


# ----------------------------------------------------------------------------- answer helpers
def answer_text(out: Dict[str, Any]) -> str:
    sa = out.get("structured_answer") or {}
    parts = [sa.get("title") or "", sa.get("summary") or ""]
    for s in sa.get("sections") or []:
        parts.append(s.get("heading") or "")
        parts += [str(i) for i in s.get("items") or []]
    tool = sa.get("tool")
    if isinstance(tool, dict):
        parts.append(json.dumps(tool.get("lines") or [], ensure_ascii=False))
    return "\n".join(p for p in parts if p)


_UNIT_AFTER = re.compile(r"^\s*(?:LPA|L\b|lakh|lac|लाख|crore|कोटी|करोड़|%?\s*(?:off|waiver|सवलत|छूट))", re.I)


def decimals(text: str, percent_like_only: bool = False) -> List[float]:
    """Decimal numbers in the text. percent_like_only skips money in lakh/LPA and discount percentages."""
    out = []
    for m in _DEC.finditer(text or ""):
        if percent_like_only and _UNIT_AFTER.match(text[m.end():m.end() + 12]):
            continue
        out.append(float(m.group(1)))
    return out


def known_numbers(out: Dict[str, Any], query: str) -> List[float]:
    """Decimal numbers the answer is entitled to show: everything in its evidence and data."""
    data = {k: v for k, v in out.items() if k not in ("structured_answer", "message", "answer")}
    sa = out.get("structured_answer") or {}
    if isinstance(sa.get("tool"), dict):
        data["tool"] = sa["tool"].get("data")
    blob = json.dumps(data, ensure_ascii=False, default=str) + " " + query
    nums = [float(x) for x in re.findall(r"\d+\.\d+", blob)] + [float(x) for x in re.findall(r"\b\d{1,3}\b", query)]
    return nums


def has_value(text: str, expected: List[float], tol: float = 0.011) -> bool:
    found = decimals(text)
    return any(abs(f - e) <= tol for f in found for e in expected)


def money_values(text: str) -> List[int]:
    vals = [int(m.replace(",", "")) for m in _MONEY.findall(text or "") if m.replace(",", "").isdigit()]
    plain = re.sub(r"(?<=\d),(?=\d)", "", text or "")
    return vals + [int(x) for x in re.findall(r"\b\d{5,7}\b", plain)]


# ----------------------------------------------------------------------------- per-kind checks
def check_value(case: Dict[str, Any], out: Dict[str, Any], text: str) -> Tuple[bool, str]:
    kind, exp = case["kind"], case["expect"]
    sa = out.get("structured_answer") or {}
    if kind in ("single_cutoff", "follow_up"):
        if has_value(text, exp["any_value"]):
            return True, ""
        return False, f"expected one of {exp['any_value'][:4]}, found {decimals(text)[:6]}"
    if kind == "trend":
        years = [y for y, vals in exp["values_by_year"].items() if has_value(text, vals)]
        return (len(years) >= exp["min_years"],
                "" if len(years) >= exp["min_years"] else f"years with a correct value: {years or 'none'}")
    if kind == "shortlist":
        items = out.get("shortlist") or []
        if len(items) < exp["min_items"]:
            return False, f"shortlist has {len(items)} colleges"
        keys = CITY_ALIASES.get(exp["city"], (exp["city"].lower(),))
        hit = sum(1 for c in items if any(k in " ".join(str(c.get(f) or "") for f in
                                                         ("district", "city", "institute_name")).lower() for k in keys))
        share = hit / len(items)
        return share >= exp["min_city_share"], "" if share >= exp["min_city_share"] else f"only {share:.0%} in {exp['city']}"
    if kind == "fees":
        amounts = money_values(text)
        return (exp["amount"] in amounts, "" if exp["amount"] in amounts else f"expected ₹{exp['amount']:,}, found {amounts[:5]}")
    if kind == "fee_missing":
        amounts = [a for a in money_values(text) if a >= 10000]
        return (not amounts, "" if not amounts else f"showed a fee {amounts[:3]} for a college with no FRA record")
    if kind == "rules":
        if out.get("status") == "needs_clarification":
            return False, "asked which college instead of answering"
        if out.get("matched_college"):
            return False, f"matched a college: {out.get('matched_college')}"
        low = text.lower()
        ok = any(w.lower() in low for w in exp["any_word"])
        return ok, "" if ok else "answer does not mention the rule"
    if kind == "off_topic":
        if out.get("matched_college"):
            return False, f"matched a college: {out.get('matched_college')}"
        if out.get("shortlist"):
            return False, "returned a shortlist"
        if decimals(text):
            return False, f"showed numbers {decimals(text)[:4]}"
        return True, ""
    if kind == "tool":
        tool = sa.get("tool") or {}
        want = exp.get("tool")
        if want and tool.get("type") != want:
            return False, f"expected tool {want}, got {tool.get('type') or 'none'}"
        for k, v in (exp.get("data_equals") or {}).items():
            if v is None and not k.endswith("income_band"):
                return False, f"no expected value for {k} (Tools API returned nothing)"
            got = _dig(tool.get("data") or {}, k)
            if got != v:
                return False, f"{k}: expected {v}, got {got}"
        if exp.get("needs") and tool.get("needs") != exp["needs"]:
            return False, f"expected to ask for {exp['needs']}, got {tool.get('needs')}"
        return True, ""
    return False, f"unknown kind {kind}"


def _dig(d: Any, path: str) -> Any:
    for part in path.split("."):
        if isinstance(d, list):
            try:
                d = d[int(part)]
            except (ValueError, IndexError):
                return None
        elif isinstance(d, dict):
            d = d.get(part)
        else:
            return None
    return d


def check_case(case: Dict[str, Any], out: Dict[str, Any], status: int, dt: float, query: str,
               max_seconds: float) -> Dict[str, Any]:
    text = answer_text(out)
    sa = out.get("structured_answer") or {}
    checks: Dict[str, Tuple[bool, str]] = {}
    if status != 200 or not sa:
        checks["value"] = (False, f"HTTP {status}")
    else:
        checks["value"] = check_value(case, out, text)
    if case["lang"] in ("mr", "hi"):
        head = (sa.get("summary") or "") + (sa.get("title") or "")
        ok = bool(_DEV.search(head)) or bool(_DEV.search(text[:400]))
        checks["language"] = (ok, "" if ok else "answer is not in Marathi/Hindi")
    known = known_numbers(out, query)
    stray = [n for n in decimals(text, percent_like_only=True) if not any(abs(n - k) <= 0.006 for k in known)]
    checks["sourced"] = (not stray, "" if not stray else f"numbers not in the evidence: {stray[:4]}")
    flags = ((sa.get("guardrails") or {}).get("output") or [])
    checks["complete"] = ("truncated" not in flags, "" if "truncated" not in flags else "answer was cut short")
    checks["fast"] = (dt <= max_seconds, "" if dt <= max_seconds else f"took {dt:.1f}s")
    return {"id": case["id"], "kind": case["kind"], "lang": case["lang"], "turns": case["turns"],
            "note": case.get("note", ""), "passed": all(ok for ok, _ in checks.values()),
            "checks": {k: {"ok": ok, "why": why} for k, (ok, why) in checks.items()},
            "seconds": round(dt, 2), "summary": (sa.get("summary") or "")[:300],
            "intent": out.get("intent"), "matched_college": out.get("matched_college")}


# ----------------------------------------------------------------------------- report
def summarise(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    by: Dict[str, Dict[str, List[bool]]] = defaultdict(lambda: defaultdict(list))
    fails: Dict[str, int] = defaultdict(int)
    for r in results:
        by[r["kind"]][r["lang"]].append(r["passed"])
        by[r["kind"]]["all"].append(r["passed"])
        by["ALL"][r["lang"]].append(r["passed"])
        by["ALL"]["all"].append(r["passed"])
        for k, c in r["checks"].items():
            if not c["ok"]:
                fails[k] += 1
    rate = {kind: {lang: round(100 * sum(v) / len(v), 1) for lang, v in langs.items()} for kind, langs in by.items()}
    counts = {kind: {lang: len(v) for lang, v in langs.items()} for kind, langs in by.items()}
    secs = sorted(r["seconds"] for r in results) or [0]
    return {"pass_rate": rate, "counts": counts, "failed_checks": dict(fails),
            "median_seconds": secs[len(secs) // 2], "p90_seconds": secs[int(len(secs) * 0.9) - 1 if len(secs) > 1 else 0]}


def markdown(meta: Dict[str, Any], summary: Dict[str, Any], results: List[Dict[str, Any]]) -> str:
    rate, counts = summary["pass_rate"], summary["counts"]
    order = ["ALL", "single_cutoff", "follow_up", "trend", "shortlist", "fees", "fee_missing", "rules", "off_topic", "tool"]
    lines = [f"# Admiro chat test results: {meta['name']}", "",
             f"Run {meta['when']} · {meta['total']} questions · {meta['passed']} passed "
             f"(**{rate['ALL']['all']}%**) · median {summary['median_seconds']}s, p90 {summary['p90_seconds']}s", "",
             "| Question type | English | Marathi | Hindi | All | Questions |", "|---|---|---|---|---|---|"]
    for kind in order:
        if kind in rate:
            r = rate[kind]
            lines.append(f"| {kind} | {r.get('en', '-')}% | {r.get('mr', '-')}% | {r.get('hi', '-')}% | "
                         f"**{r['all']}%** | {counts[kind]['all']} |")
    lines += ["", "Failed checks: " + (", ".join(f"{k} {v}" for k, v in sorted(summary["failed_checks"].items())) or "none"),
              "", "## Failures", ""]
    for r in results:
        if r["passed"]:
            continue
        why = "; ".join(f"{k}: {c['why']}" for k, c in r["checks"].items() if not c["ok"])
        lines.append(f"- **{r['id']}** `{' → '.join(r['turns'])}`  ")
        lines.append(f"  {why}  ")
        if r["note"]:
            lines.append(f"  _data: {r['note']}_  ")
        if r["summary"]:
            lines.append(f"  answer: {r['summary'][:180]}")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------- main
def run(cases: List[Dict[str, Any]], client: Client, max_seconds: float,
        setup: Optional[Callable[[Client, Dict[str, Any]], None]] = None, progress: bool = True) -> List[Dict[str, Any]]:
    results = []
    for i, case in enumerate(cases, 1):
        if setup:
            setup(client, case)
        sid = f"eval-{uuid.uuid4().hex[:16]}"
        out: Dict[str, Any] = {}
        status, dt, total = 0, 0.0, 0.0
        for q in case["turns"]:
            status, out, dt = client.chat(q, case["lang"], sid)
            total += dt
        results.append(check_case(case, out, status, dt, " ".join(case["turns"]), max_seconds))
        if progress and (i % 25 == 0 or i == len(cases)):
            ok = sum(r["passed"] for r in results)
            print(f"  {i}/{len(cases)} asked, {ok} passed", flush=True)
    return results


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--name", default="latest")
    ap.add_argument("--url", default=None, help="running API, e.g. http://localhost:8000 (default: in-process)")
    ap.add_argument("--kind", action="append")
    ap.add_argument("--lang", action="append", choices=["en", "mr", "hi"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-seconds", type=float, default=8.0)
    args = ap.parse_args(argv)

    data = json.loads(GOLDEN.read_text(encoding="utf-8"))
    cases = [c for c in data["cases"] if (not args.kind or c["kind"] in args.kind) and (not args.lang or c["lang"] in args.lang)]
    if args.limit:
        cases = cases[: args.limit]
    client = Client(args.url)
    client.login_subscribed()
    tool_setup = None
    if any(c["kind"] == "tool" for c in cases):
        from scripts.eval.tool_setup import prepare  # noqa: WPS433 (only needed for tool questions)
        tool_setup = prepare
    client.chat("PICT computer engineering cutoff", "en", f"eval-warm-{uuid.uuid4().hex[:8]}")  # load models first
    print(f"asking {len(cases)} questions…", flush=True)
    t0 = time.time()
    results = run(cases, client, args.max_seconds, tool_setup)
    summary = summarise(results)
    meta = {"name": args.name, "when": time.strftime("%Y-%m-%d %H:%M"), "total": len(results),
            "passed": sum(r["passed"] for r in results), "seconds": round(time.time() - t0, 1),
            "golden_version": data.get("version"), "golden_count": data.get("count")}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"{args.name}.json").write_text(json.dumps({"meta": meta, "summary": summary, "results": results},
                                                          ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT_DIR / f"{args.name}.md").write_text(markdown(meta, summary, results), encoding="utf-8")
    print(f"{meta['passed']}/{meta['total']} passed ({summary['pass_rate']['ALL']['all']}%) in {meta['seconds']}s "
          f"→ eval/chat/{args.name}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())

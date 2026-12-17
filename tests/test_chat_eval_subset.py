# -*- coding: utf-8 -*-
"""60 questions from the chat test set, every question type in English, Marathi and Hindi; all must pass.

The full test set (tests/golden/chat_questions.json, 309 questions) is scored by
scripts/eval/run_chat_eval.py (see eval/chat/README.md). This test runs a spread of it in the normal
pytest run: cutoffs, follow-ups, trends, shortlists, fees, missing fees, CAP rules, off-topic and all
8 tool question types.
"""
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "agents")):
    if p not in sys.path:
        sys.path.insert(0, p)

from scripts.eval import run_chat_eval as ev  # noqa: E402
from scripts.eval.tool_setup import prepare  # noqa: E402

CASE_IDS = [
    # single_cutoff
    "single_cutoff-en-001", "single_cutoff-mr-014", "single_cutoff-hi-027", "single_cutoff-en-037",
    "single_cutoff-mr-050", "single_cutoff-hi-063", "single_cutoff-en-073", "single_cutoff-mr-086",
    "single_cutoff-hi-099",
    # follow_up
    "follow_up-en-121", "follow_up-mr-125", "follow_up-hi-129", "follow_up-en-130", "follow_up-mr-134",
    "follow_up-hi-138",
    # trend
    "trend-en-145", "trend-mr-149", "trend-hi-153", "trend-en-154", "trend-mr-158", "trend-hi-162",
    # shortlist
    "shortlist-en-175", "shortlist-mr-179", "shortlist-hi-183", "shortlist-en-184", "shortlist-mr-188",
    "shortlist-hi-192",
    # fees
    "fees-en-205", "fees-mr-209", "fees-hi-213", "fees-en-214", "fees-mr-218", "fees-hi-222",
    # fee_missing
    "fee_missing-en-235", "fee_missing-mr-239", "fee_missing-hi-243",
    # rules
    "rules-en-250", "rules-mr-254", "rules-hi-258", "rules-en-259", "rules-mr-263", "rules-hi-267",
    # off_topic
    "off_topic-en-268", "off_topic-mr-272", "off_topic-hi-276", "off_topic-en-277", "off_topic-mr-281",
    "off_topic-hi-285",
    # tool
    "tool-en-286", "tool-mr-290", "tool-hi-294", "tool-en-295", "tool-mr-299", "tool-hi-303", "tool-en-304",
    "tool-mr-308", "tool-hi-288", "tool-en-289", "tool-mr-293", "tool-hi-297",
]


class ChatEvalSubsetTests(unittest.TestCase):
    def setUp(self):
        # The eval client turns the chat cache off for the whole process; put it back afterwards.
        from admiro_backend.config.settings import settings
        saved = {k: getattr(settings, k) for k in ("RATE_LIMIT_ENABLED", "CHAT_CACHE_TTL_SECONDS")}
        env = os.environ.get("CHAT_CACHE_TTL_SECONDS")

        def restore():
            for k, v in saved.items():
                setattr(settings, k, v)
            if env is None:
                os.environ.pop("CHAT_CACHE_TTL_SECONDS", None)
            else:
                os.environ["CHAT_CACHE_TTL_SECONDS"] = env
        self.addCleanup(restore)

    def test_key_questions_still_pass(self):
        golden = json.loads((ROOT / "tests" / "golden" / "chat_questions.json").read_text(encoding="utf-8"))
        by_id = {c["id"]: c for c in golden["cases"]}
        cases = [json.loads(json.dumps(by_id[i])) for i in CASE_IDS]  # copies: prepare() writes expected values
        client = ev.Client()
        client.login_subscribed()
        client.chat("Hello", "en", "eval-warmup")  # first answer loads models; keep it out of the timing
        # Speed is measured by the scorer, not here (test machines vary); everything else must pass.
        results = ev.run(cases, client, max_seconds=120, setup=prepare, progress=False)
        failed = [f"{r['id']}: " + "; ".join(f"{k} {c['why']}" for k, c in r["checks"].items() if not c["ok"])
                  for r in results if not r["passed"]]
        self.assertEqual(failed, [], "\n" + "\n".join(failed))


if __name__ == "__main__":
    unittest.main()

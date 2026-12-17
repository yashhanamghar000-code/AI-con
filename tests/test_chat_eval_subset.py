# -*- coding: utf-8 -*-
"""A fixed set of 41 chat test-set questions that pass today; they must keep passing.

The full test set (tests/golden/chat_questions.json, 309 questions) is scored by
scripts/eval/run_chat_eval.py. Many of its questions still fail (see eval/chat/README.md), so this
test only guards the ones that pass now: fees, missing fees, all 8 tool question types, off-topic,
some shortlists, rules, cutoffs and trends, spread over English, Marathi and Hindi.
When a chat fix makes more questions pass, add their ids here.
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
    "fees-en-205", "fees-mr-206", "fees-hi-207", "fees-en-208", "fees-mr-209", "fees-hi-210", "fees-en-211",
    "fee_missing-en-235", "fee_missing-mr-236", "fee_missing-hi-237", "fee_missing-en-238",
    # one question for each of the 8 tool question types
    "tool-en-286", "tool-hi-288", "tool-mr-290", "tool-en-292", "tool-hi-294", "tool-mr-296",
    "tool-en-298", "tool-hi-300", "tool-mr-302", "tool-en-304", "tool-hi-306", "tool-mr-308",
    "off_topic-en-271", "off_topic-mr-272", "off_topic-hi-273", "off_topic-en-274", "off_topic-mr-275",
    "shortlist-en-181", "shortlist-mr-182", "shortlist-hi-183", "shortlist-en-184", "shortlist-mr-185",
    "rules-en-253", "rules-mr-254", "rules-hi-255",
    "single_cutoff-en-049", "single_cutoff-mr-050", "single_cutoff-hi-051",
    "trend-en-157", "trend-mr-158",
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

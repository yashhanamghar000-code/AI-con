# Admiro chat test set

285 questions in English, Marathi and Hindi (`tests/golden/chat_questions.json`), each with the correct
answer taken from official data: CET Cell cutoff files and FRA fee records. Nothing is typed by hand.

## Run it

```bash
ENVIRONMENT=test RATE_LIMIT_ENABLED=false python scripts/eval/run_chat_eval.py            # → eval/chat/latest.md
ENVIRONMENT=test RATE_LIMIT_ENABLED=false python scripts/eval/run_chat_eval.py --kind single_cutoff --lang mr
python scripts/eval/build_golden.py   # rebuild the questions after the data changes
```

Each answer is checked for: the right value (or "not available" when there is no record), the right
language, every decimal number traceable to the response's own evidence, not cut short, and answered
within 8 seconds. `baseline.md` is the starting score (Dec 2026); compare `latest.md` against it.

## Starting score: 31.9% (91 / 285)

| Question type | Score | Main cause |
|---|---|---|
| Single cutoff | 5% | The cutoff search matches the category only as an exact seat code (`GOPENS`), so "OPEN", "OBC" or "SC" in a question finds nothing. |
| Follow-up ("what about round 2?") | 0% | The college from the previous question is not carried over: the bot asks "which college?". |
| Trend over years | 10% | Same category matching problem as single cutoffs. |
| Shortlist | 50% | Long shortlists (around 30 colleges) are cut short by the answer length limit. |
| Fees / no fee record | 100% | Correct FRA fees; "not available" when there is no record. |
| CAP rules | 39% | Rule questions without a college name ("what is freeze, float and slide?") get "which college do you mean?". |
| Off-topic | 83% | "JEE cutoff for IIT Bombay" matches "Ideal Institute of Technology" through the letters "IIT". |

Other problems found while building the scorer:
- With no percentile in the profile, the personalised shortlist assumes 85 (`orchestrator.py`,
  `_handle_personalized_student_query`). That is made-up data.
- The "for me" trigger for personalised answers also matches "for **me**chanical", so mechanical
  engineering cutoff questions get a personalised shortlist instead of the cutoff.
- A "no records found" answer can include raw text from the evidence (for example a stray
  "96.2552756" from another college).

## Quick check in the normal test run

`tests/test_chat_eval_subset.py` asks 41 questions from the test set that pass today (fees, missing
fees, all 8 tool question types, off-topic, shortlists, rules, cutoffs, trends; English, Marathi and
Hindi) and fails if any of them stops passing. It runs with the normal `pytest tests/` command
(about 15 seconds). When a fix makes more questions pass, add their ids to `CASE_IDS` there.

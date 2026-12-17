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

## Scores

| Date | Questions | Score | What changed |
|---|---|---|---|
| Dec 2026 (`baseline.md`) | 285 | 31.9% | Starting point |
| Dec 2026 | 309 | 37.2% | Chat runs the planner tools (24 tool questions added) |
| Dec 2026 (`latest.md`) | 309 | **100%** | Chat bug fixes below |

Starting score by question type: single cutoff 5%, follow-up 0%, trend 10%, shortlist 50%,
fees 100%, CAP rules 39%, off-topic 83%.

## Bugs the test set found, and the fixes

| Problem | Fix |
|---|---|
| Cutoff search matched the category only as an exact seat code (`GOPENS`), so "OPEN", "OBC", "SC" found nothing. | `match_category_codes` in `cutoff_agent.py`: a category word means the general state-level seat (`GOPENS`), else its home/other-university seats; exact codes still match only themselves. |
| Branch short forms (ENTC, IT, CSE, AI&DS, data science) were not understood; college-name words ("Pune", "Technology") matched broken branch names such as "Civil Engineering Pune". | `extract_branch` checks short forms first, ignores words from the college's own name and prefers the branch listed in more years. |
| COEP's cutoffs before 2025-26 are stored under its old code 06006. | The cutoff index merges old codes into the current one (`merge_code_variants`). |
| "What about round 2?" lost the college. | Short follow-ups that only change the round, year, category or branch reuse the last cutoff question in the session; any other question clears it. |
| Rules questions ("what is freeze, float and slide?") got "which college do you mean?". | Routed to the CAP guidance topics; new "freeze, float and slide" topic (EN/MR/HI) from the CET Cell brochure rules; Marathi/Hindi rule words added to the query normaliser. |
| "IIT" matched "Ideal Institute of Technology". | No automatic acronyms for national institutes; IIT/NIT/IIIT/BITS/AIIMS questions get a clear answer (JoSAA / MCC counselling, not CAP). |
| Long shortlists were cut off. | Text shows a 12-row table, 3 colleges in detail per group and the 3 latest cutoffs per college; the cards and PDF keep the full list. |
| "Computer Engineering" did not match "Computer Science and Engineering" (most Vidarbha and Marathwada colleges). | Treated as the same discipline. |
| The personalised shortlist assumed 85 percentile when the profile had none; answers showed "Category: OPEN" for students who never gave a category. | No assumed percentile (the normal answer runs instead); an unknown category stays unknown. |
| "For me" matched "for **me**chanical". | Whole-phrase match. |
| "2019-20" was not read as a year, so the bot answered with 2025-26 data. | Years before 2020 are read; the answer says no records exist for that year. |
| The 2026-27 model predicted ~92.8 for VJTI Computer (above 99.9 every year). | Predictions more than 3 percentile points from the latest official cutoff are hidden. |

Regression tests: `tests/test_chat_bug_fixes.py`.

Every question in the test set passes now, so it no longer finds new problems. The next step is to add
harder questions (more colleges, misspellings, mixed-language questions, multi-step conversations).

## Quick check in the normal test run

`tests/test_chat_eval_subset.py` asks 60 questions from the test set (every question type, 20 each in
English, Marathi and Hindi) and fails if any of them stops passing. It runs with the normal
`pytest tests/` command (about 20 seconds).

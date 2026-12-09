# College recognition, chat grounding, profile, model tiers, Journey, navigation

## 1. Root causes found
| Area | Root cause |
|---|---|
| Colleges tier | Tier was `closing_percentile(latest historical year) − student percentile`, i.e. a **historical cutoff presented as a prediction**. The deployed `model_artifacts/cutoff_regressor_*` model trained on 3 years with no year feature and a random split, so it is not a forecaster. |
| Entity recognition | One difflib-style resolver, no alias layer; abbreviations (COEP, PICT, VJTI) and typos failed; a code changes across years (COEP 06006 → 16006) so identity fragmented. |
| Chat | Everything routed through cutoff/info flows; no deterministic placement/guidance/chance route; comparison service returned **fabricated placement defaults** (`550000 / 1800000 / 75%`) for unknown colleges. |
| Profile | Profile updates in chat only changed in-memory session state, never the stored profile; hypotheticals were not distinguished from updates. |
| Journey | Stages and their done/current/upcoming status were hardcoded in `Journey.tsx` and the mobile screen. |
| Navigation | "Website" button in the app header; `Logo` defaulted to `/` (public landing) even for logged-in users. |
| Config bug found while testing | `.env` loader did not strip inline `# comments`, so copying `.env.example` made `ENVIRONMENT` garbage. Fixed + tested. |

## 2. What was implemented
**Entity resolution** — `scripts/agents/entity_resolution.py`, `data/college_aliases.json`, `data/institute_code_aliases.json`. Layers: code → exact official name → alias/auto-alias → fuzzy (strict thresholds, margin rule, typo rule) → optional semantic hook. Ambiguous input ("D.Y. Patil", "Sinhgad") returns a clarification question with candidates; similar names are never merged; every result carries confidence and the layer that matched. Wired into `Orchestrator.answer()`; the matched college is pinned per session for "its placements" follow-ups.

**Chat pipeline** — `scripts/agents/query_router.py` (deterministic intent router), `data/admission_guidance.json` (process guidance with source, **no dates**). Placement answers come only from the verified metrics store with source + year, else "not available in my records". "Can I get X at Y with N percentile" uses the forecaster. Comparison placements no longer fabricate (`status: unavailable`).

**Profile** — `neev_backend/services/profile/profile_service.py`: explicit statements ("my percentile is now 85", "change my category to OBC") are validated, saved server-side for the authenticated principal only, and confirmed in the reply; hypotheticals/invalid values change nothing. Known fields are not re-asked (`profile_missing` lists only genuinely unknown ones). Permanent profile ≠ conversation context ≠ per-query filters.

**Model-based tiers** — `scripts/cutoff_forecaster.py` (`forecast-v3`, trained 2020-21…2025-26, forecasts 2026-27). `neev_backend/services/cutoff/search_service.py` now classifies **only** from the prediction (Reach < −2.0, Target −2.0…+2.5, Safety > +2.5 vs predicted cutoff; thresholds are module constants). Each item carries a `prediction` block (predicted cutoff, interval, difference, model version, training period, status, reason) and a separate `historical_cutoff`. When the model abstains the tier is `unavailable` with a reason — **no historical fallback**, on server and on both clients.

**Journey** — migration 4 (`scripts/db.py`): `journey_events`, `journey_event_revisions`, `journey_refresh_log`, `journey_checklist`, `journey_notifications` (UNIQUE `dedupe_key`). `neev_backend/services/journey/journey_service.py`, `neev_backend/api/routes/journey_routes.py`, `scripts/journey_refresh.py`. Events require an https URL on an allow-listed official domain; dates exist only if literally in the notice; changes create a revision and one notification per user per revision; the UI shows last-verified time and "unable to verify" when stale.

**Navigation** — `neev-web/src/lib/routes.ts` (`homeRoute()`); `Logo` is a router `Link` to it (`/app` when logged in), with focus ring and `aria-label`; "Website" button removed.

## 3. Prediction validation (full report: `reports/PREDICTION_VALIDATION_REPORT.md`)
Rolling-origin, percentile-only. Held-out MAE over **all** segments: 9.1 / 10.6 / 9.4 points (2023-24 / 24-25 / 25-26), R² 0.61–0.76 — only modestly better than the last-year baseline. The model therefore **abstains**: it serves 24.3 % of segments with MAE 2.49 and refuses the rest (volatile, short-history, or low-accuracy percentile bands). Users will see "Prediction unavailable" for most low-cutoff programmes by design.

## 4. Official data sources
- CET Cell: https://cetcell.mahacet.org/ (notices, CAP schedule). There is **no public API**; ingestion reads anchor text from the public notices page only, honours `robots.txt`, runs at most once per 6 h, and never logs in or bypasses portal controls.
- Historical cutoffs: official CAP cutoff PDFs already in `cutoffs/phase3_final_staging`.
- Allow-listed Journey domains: `*.mahacet.org`, `dtemaharashtra.gov.in`, `maharashtra.gov.in` (`JourneyService.ALLOWED_SOURCE_SUFFIXES`).
- Operators can enter an event manually with `POST /api/journey/admin/events` (admin role, audited).

## 5. Run / test
```
.venv/Scripts/python.exe scripts/cutoff_forecaster.py            # retrain + rewrite validation report
.venv/Scripts/python.exe scripts/journey_refresh.py --year 2026-27 [--force]   # schedule via cron, ≥6 h apart
.venv/Scripts/python.exe scripts/backup_db.py                    # BEFORE deploying migration 4
.venv/Scripts/python.exe -m unittest discover -s tests -p "test_*.py"
cd neev-web && npm run build ; cd ../neev-app && node node_modules/typescript/bin/tsc --noEmit
```
New test files: `test_model_tiering`, `test_entity_resolution_chat`, `test_chat_routing`, `test_profile_integration`, `test_journey`, `test_navigation_and_journey_ui`. The full suite rewrites `model_artifacts/v2_candidate`, `reports/ML_DATASET_AUDIT_REPORT.*` and `vector_index/chroma.sqlite3`; `git checkout` them afterwards.

## 6. New / changed files
New: `scripts/agents/{entity_resolution,query_router}.py`, `scripts/{cutoff_forecaster,journey_refresh}.py`, `data/{college_aliases,institute_code_aliases,admission_guidance}.json`, `model_artifacts/forecast_v3/`, `reports/PREDICTION_VALIDATION_REPORT.md`, `neev_backend/services/{profile,journey}/`, `neev_backend/api/routes/journey_routes.py`, `neev-web/src/lib/routes.ts`, six test files above.
Changed: `scripts/agents/orchestrator.py`, `scripts/college_comparison_service.py`, `scripts/db.py`, `scripts/api_server.py`, `neev_backend/services/{cutoff/search_service,chat/chat_service,chat/context_builder}.py`, `neev_backend/config/settings.py`, `neev_backend/api/routes/__init__.py`; web: `lib/api.ts`, `components/{brand/Logo,app/Shell,app/CollegeCard,ui/atoms}.tsx`, `pages/app/{Details,Journey}.tsx`; mobile: `lib/api.ts`, `constants/Theme.ts`, `app/(tabs)/{colleges,index,journey}.tsx`.
Backups: `backups/neev-sqlite-20261209T170653Z.db` (taken before migration 4, integrity verified, git-ignored).

## 7. Remaining limitations
- **Prediction coverage is low (24 %)** by design; improving it needs more data (seat matrix, category-wise vacancy, institute-level covariates), not a different threshold. Institute codes that changed across years need verification (`needs_manual_verification` in `institute_code_aliases.json`).
- Journey ingestion depends on the CET Cell page structure; if it changes or blocks, the feed goes "stale/unable to verify" instead of guessing. Notification rows are created and deduplicated, but no push/email delivery job consumes them yet.
- Semantic (embedding) resolution layer is a hook; it is not enabled by default and the LLM is not used for resolution.
- Web `localStorage` profile fallback (Pune / OPEN / Computer Engineering) still exists for guests; the server profile is authoritative in chat. Removing it needs a UX decision for the guest first-run flow.
- Navigation/UI contracts are tested at source level (no browser runner in the repo); no Playwright run was performed, so visual behaviour was not verified in a browser.
- Placement/hostel/ranking answers depend on `CollegeMetricsService` and the RAG index coverage; colleges without data answer "not available".

# AI-CON Forensic Architecture & Data Integrity Audit Report (Phase 0)

**Date:** 2026-11-22  
**Target Repository:** `AI_CON_Project_Clean`  
**Branch:** `dev-v1` (HEAD commit: `b10b3b6`)  
**Audit Status:** Complete — Strictly Read-Only Forensic Analysis  

---

## 1. Executive Summary & Core Verdict

In compliance with `AI_CON_Architecture_and_Implementation_Prompt.md`, a complete forensic audit of the AI-CON code, datasets, machine learning models, database instances, and test suites was conducted without modifying production code or data.

### Key Audit Findings:
1. **Verified Cutoff Records Claim:** The claim of **181,137 official cutoff records** was empirically checked across `cutoffs/phase3_final_staging/` (years 2020–21 through 2025–26). The dataset contains exactly **2,013 institute-year JSON records** totaling **181,137 individual round-by-round cutoff entries**.
2. **The "Missing Elite Colleges" Root Cause Identified:**
   - Colleges like **COEP (06006)**, **VJTI (03012)**, **SPIT (03215)**, and **PICT (06271)** **do exist** with full historical GOPENS Computer Engineering cutoffs in the dataset.
   - However, in `scripts/college_discovery.py` (Line 266), candidate discovery applies an aggressive attainment filter:
     ```python
     if cut_pct > percentile + 6.0:  # For 93.00, drops anything > 99.00
         continue
     ```
     Because COEP (99.88%+), VJTI (99.91%+), and SPIT (99.50%+) have cutoffs above 99.00%, **they are eliminated during candidate discovery before Reach classification can ever occur**. This violates Principle 1 ("Discover first, evaluate second").
3. **Pointers & Code Mappings:**
   - In `scripts/college_discovery.py` Line 45, code `06273` is mislabeled as Cummins College of Engineering for Women; in official DTE and dataset records, `06273` is **Vishwakarma Institute of Technology (VIT Pune)**, while Cummins is `06276`.
4. **Feasibility vs. Quality Separation:**
   - `scripts/roi_service.py` and `scripts/popularity_service.py` currently implement strict anti-hallucination contracts (abstaining from arbitrary tiers when FRA fee disclosures or NIRF placement figures are missing).
   - However, candidate ranking currently sorts by cutoff percentile without an explicit master candidate pool representation.

---

## 2. Architecture & Data Flow Map

```
┌────────────────────────────────────────────────────────┐
│               User Prompt / Options Query              │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│  Query Parser (`scripts/query_intelligence.py`)        │
│  - Extracts: exam, score, category, branch, location   │
│  - Current status: Fully parses 93%ile GOPENS query    │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│  Orchestrator (`scripts/agents/orchestrator.py`)       │
│  - Routes multi-college discovery requests             │
│  - Delegates to `StructuredCollegeDiscoveryService`    │
└───────────────────────────┬────────────────────────────┘
                            │
         ┌──────────────────┴──────────────────┐
         ▼                                     ▼
┌───────────────────────────────┐ ┌───────────────────────────────┐
│ Discovery & Master Filter     │ │ Cutoff Evidence Engine        │
│ (`scripts/college_discovery.py│ │ (`scripts/agents/cutoff_agent`)
│ - Locality scope: Maharashtra │ │ - Data: 181,137 records       │
│ - Strict branch normalization │ │ - Preserves exact GOPENS tags │
│ - ⚠️ Issue: Drops cutoffs >99 │ │ - 389 unique institutes       │
└───────────────┬───────────────┘ └───────────────┬───────────────┘
                │                                 │
                └─────────────────┬───────────────┘
                                  │
                                  ▼
┌────────────────────────────────────────────────────────┐
│ Candidate Enrichment & Evaluation                      │
│ - Prediction Service (`model_artifacts/*.joblib`)      │
│ - Quality / Fee / ROI (`scripts/roi_service.py`)       │
│ - Popularity Service (`scripts/popularity_service.py`) │
│ - Feasibility Tiering (Reach, Target, Safety)          │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│ Response Serialization & UI Presentation               │
│ - FastAPI Backend (`scripts/api_server.py`)            │
│ - Frontend UI (`frontend/app.js` & `index.html`)       │
│ - PDF Generator (`scripts/pdf_generator.py`)           │
└────────────────────────────────────────────────────────┘
```

---

## 3. Dataset, Master Code & Coverage Verification

### 3.1 Official Institute Coverage Audit
We audited the actual presence of the 5 key benchmark institutes in `cutoffs/phase3_final_staging/`:

| Institute Name | Official DTE Code | Dataset Status | CE Course Code | GOPENS Historical Cutoff Available? |
| :--- | :--- | :--- | :--- | :--- |
| **COEP Technological University** | `06006` | Present | `600624510` | Yes (2020-21 through 2025-26, ~99.88%+) |
| **VJTI Mumbai** | `03012` | Present | `301224510` | Yes (2020-21 through 2025-26, ~99.91%+) |
| **SPIT Mumbai** | `03215` | Present | `0321524510` | Yes (2020-21 through 2025-26, ~99.50%+) |
| **PICT Pune** | `06271` | Present | `0627124510` | Yes (2020-21 through 2025-26, ~99.45%+) |
| **VIT Pune** | `06273` | Present | `0627324510` | Yes (2020-21 through 2025-26, ~98.94%+) |

**Critical Observation:** None of these institutes are missing from the dataset. They were missing from the user's result list solely because discovery was prematurely thresholding candidates against the applicant's score.

### 3.2 Dataset Inventory & Provenance

- **Cutoffs Directory:** `cutoffs/phase3_final_staging`
  - Years covered: `2020-21`, `2021-22`, `2022-23`, `2023-24`, `2024-25`, `2025-26`
  - Total college files: **2,013**
  - Total cutoff entries: **181,137** (Verified via byte-level JSON audit)
- **Database (`ai_con_app.db`):**
  - SQLite tables: `users` (33), `student_profiles` (43), `chat_history` (136), `conversation_sessions` (7).
- **Model Artifacts (`model_artifacts/`):**
  - `cutoff_regressor_percentile.joblib`, `cutoff_regressor_rank.joblib`, `label_encoders.joblib`, `evaluation_report.json`.

---

## 4. Test Suite Audit

Running the test discovery suite across `tests/` yielded:
- **Discovered Test Cases:** 252 tests.
- **Root-Level Execution (Host Environment):** 248 tests run.
  - Passing tests: **221 tests**
  - Failures/Errors: **19 tests** (due to missing optional modules in the bare host Python environment, such as `weasyprint`, `fastapi`, and `sklearn`, which reside inside the Docker image).
  - Regression Query Tests: `tests/test_regression_exact_query.py` passes **29/29 tests**.

---

## 5. Identified Defects & Implementation Plan

| Defect ID | Severity | Root Cause | Proposed Solution |
| :--- | :--- | :--- | :--- |
| **DEF-01** | High | Discovery cuts off any institute with cutoff $> percentile + 6.0$ (`scripts/college_discovery.py:266`). Top colleges are dropped before tiering. | Remove score filter from candidate discovery. Discover all matching institutes in geography first; classify into Reach/Target/Safety during evaluation. |
| **DEF-02** | Medium | Mislabeled code comment in `scripts/college_discovery.py:45` where `06273` is labeled Cummins rather than VIT Pune. | Correct DTE code dictionary comments and aliases to reflect official Maharashtra DTE registry. |
| **DEF-03** | Medium | Exact branch vs. Related branch are grouped together if the user requests "Computer Engineering". | Implement strict 3-way taxonomy: Exact Match (`Computer Engineering`), Related Alternative (`CSE`, `AI&DS`), Non-Match. |
| **DEF-04** | Low | Absence of structured table formatting option in chat markdown. | Enhance response formatter to emit clean GitHub-flavored markdown tables with explicit evidence IDs. |

---

## 6. Phase Approval Request

In accordance with Section 14 of `AI_CON_Architecture_and_Implementation_Prompt.md`:
> *"Stop after the audit and wait for my approval before modifying anything."*

Phase 0 (Forensic Audit) is complete. Please review the findings and approve proceeding to **Phase 1 (Query Parsing & Orchestration Refinements)** and **Phase 2 (Master-Data & Candidate Discovery)**.

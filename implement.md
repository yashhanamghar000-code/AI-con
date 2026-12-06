# AI-CON — Comprehensive Intelligence, Data Integrity, ROI, Cache Management & Security Improvement

Act as a **Senior AI Architect, Python Backend Engineer, Data Engineer, ML Engineer, Security Engineer, and Product QA Specialist**.

You are working on my existing project:

**AI-CON — Maharashtra Engineering Admissions AI Counselling System**

Your task is to thoroughly audit, improve, and implement fixes for the problems described below. This is an existing project. Do not rebuild it from scratch or replace its architecture unnecessarily.

The objective is to make AI-CON a reliable, context-aware, data-driven college admission counselling platform that produces accurate, explainable and personalized recommendations.

---

# 1. CRITICAL PROBLEM: CANDIDATE PROFILE AND CONVERSATION STATE

I observed the following behaviour during testing.

### Test 1 — Incorrect percentile persistence

I initially received:

- Percentile: 99.50
- Category: GOPENS
- Location: Pune
- Branch: Computer Engineering

The system returned 30 colleges.

I then explicitly asked:

"Why am I getting colleges of 99.50 when I filled my percentile as 80?"

The next response displayed:

- Percentile: 80.00
- Category: GOPENS
- Location: Pune
- Branch: Computer Engineering

However, the recommendation data and predictions still appeared suspicious.

### Test 2 — Branch and category synchronization

I subsequently asked:

"Suggest 20 Mechanical Engineering colleges in Pune for 80.00 percentile OPEN"

The system displayed:

- Percentile: 80.00
- Category: GOPENS
- Location: Pune
- Branch: Mechanical Engineering

This is inconsistent because the user explicitly requested OPEN, while the application continued displaying GOPENS.

### Required implementation

Create or repair a centralized, structured candidate context.

It must contain:

- Exam name
- Admission year
- CAP cycle
- Percentile
- Merit rank
- Category
- Seat type / quota where applicable
- Preferred branch
- Related branch preference
- Preferred location
- Geographic scope
- Budget
- Other preferences

Implement the following rules:

1. Every new user message must be interpreted against the existing candidate context.
2. Explicitly updated values must overwrite old values.
3. Unmentioned values must remain unchanged during follow-up questions.
4. A new independent counselling request must not inherit irrelevant previous filters.
5. The UI, backend, recommendation engine, prediction engine and export service must all use the same validated candidate context.
6. Never maintain separate conflicting candidate profiles in different agents.
7. Maintain a clear distinction between the user's original input and normalized application values.
8. If a value is ambiguous, ask for clarification rather than silently assuming.
9. Do not let the LLM invent or overwrite candidate information.
10. Store context separately for every conversation and authenticated user.

Add a context validation layer before every recommendation request.

Example:

Previous context:
80 percentile | GOPENS | Pune | Computer Engineering

New message:
"Now show Mechanical Engineering colleges."

Expected context:
80 percentile | GOPENS | Pune | Mechanical Engineering

New message:
"Change category to OPEN."

Expected context:
80 percentile | OPEN | Pune | Mechanical Engineering

The system must never unexpectedly revert to 99.50 percentile or Computer Engineering.

---

# 2. INTELLIGENT QUERY UNDERSTANDING AND INTENT DETECTION

Audit the complete query-processing pipeline.

The system must distinguish:

- New counselling request
- Candidate profile update
- Branch change
- Location change
- Category change
- College discovery
- Exact college lookup
- Historical cutoff lookup
- Prediction request
- College comparison
- ROI ranking
- Export request
- Follow-up question

Implement structured intent extraction rather than relying exclusively on LLM-generated text.

Examples:

"Suggest 20 Mechanical Engineering colleges in Pune for 80 percentile OPEN."

Expected:
- Branch: Mechanical Engineering
- Location: Pune
- Percentile: 80
- Category: OPEN
- Requested count: 20
- Intent: College discovery

"Show me colleges across Maharashtra."

Expected:
- Geography: Maharashtra-wide
- Do not retain Pune-only filtering.

"Now show Nashik colleges."

Expected:
- Update geography to Nashik.
- Preserve percentile, category and branch.

"Compare the top 5 by placement."

Expected:
- Use the current result snapshot.
- Do not start a completely new search.

The system must also distinguish between OPEN, GOPENS, GOPENH and GOPENO.

Never silently substitute one category or seat type for another.

---

# 3. RECOMMENDATION ENGINE ACCURACY

The recommendation engine must be audited and redesigned where necessary.

### A. Candidate pool generation

Build the initial candidate pool using the canonical institute and course master.

Do not build the entire candidate pool only from cutoff records.

A college with no available historical cutoff must not automatically disappear from discovery.

Show it separately with:

"Historical cutoff data unavailable."

### B. Branch matching

Implement exact branch matching.

For example:

- Computer Engineering
- Computer Science and Engineering
- Information Technology
- Artificial Intelligence and Data Science
- Mechanical Engineering
- Electronics and Telecommunication

Do not treat different branches as identical.

Related branches may be displayed separately if the user permits them.

### C. Geographic matching

Ensure Pune-only requests return Pune colleges.

Maharashtra-wide requests must remain Maharashtra-wide.

Do not let a default city or cached result silently restrict the search.

### D. Safety, Target and Reach

Review the existing classification logic.

The classification must consider:

- Candidate percentile or rank
- Matching historical cutoff
- Matching category and seat type
- CAP round
- Admission year
- Branch
- Relevant cutoff trends

Use configurable, documented thresholds.

Do not label a college Safety merely because its cutoff is lower in an unrelated category or round.

### E. Ranking

Separate admission feasibility from student preference.

Allow ranking by:
- Admission feasibility
- Placement outcomes
- Total cost
- Location
- Accreditation
- Verified ROI indicators

Do not automatically rank colleges only by highest cutoff.

---

# 4. CRITICAL: ML PREDICTION AUDIT

My current system displays suspicious values such as:

- Multiple colleges showing approximately 99.99% predicted cutoff.
- Unrelated colleges showing identical predictions.
- One college showing 85.00% while another similar college shows 99.99%.
- Predictions that do not appear consistent with historical trends.

These outputs must be investigated.

Audit:

1. Training dataset and target variables.
2. Feature columns and their ordering.
3. Label encoders.
4. Institute code normalization.
5. Course code normalization.
6. Category and quota encoding.
7. CAP round and admission year.
8. Rank-versus-percentile target handling.
9. Model loading and preprocessing.
10. Prediction post-processing and fallback logic.

Pay special attention to:

- Four-digit versus five-digit institute codes.
- String versus integer course codes.
- Uppercase versus lowercase category labels.
- Unknown category encoding.
- Incorrect encoder reuse.
- Feature order mismatches.
- Incorrect target units.
- Negative predictions.
- Clamping predictions to artificial minimum or maximum values.
- Default predictions returned after model failures.

### Prediction requirements

- Validate inputs before inference.
- Validate model outputs after inference.
- Do not convert invalid outputs into believable-looking values.
- Do not use arbitrary default predictions.
- Do not return the same prediction for unrelated institutes without evidence.
- Compare predictions against historical data.
- Display the model's prediction year and historical reference years.
- Clearly label predictions as estimates, never official cutoffs.
- If model confidence or validation is inadequate, abstain.

Build a prediction validation report and regression tests.

---

# 5. ROI SYSTEM — COMPLETE REDESIGN

I noticed that many different colleges are showing the same ROI.

This is a major concern.

For example, multiple colleges may show the same ROI even though their fees, placement outcomes, location and other factors differ.

Audit the complete ROI pipeline.

Investigate:

- Hardcoded ROI values.
- Default values.
- Missing-value substitution.
- Incorrect college joins.
- Duplicate college identifiers.
- Cache collisions.
- Incorrect median package mapping.
- Incorrect annual fee mapping.
- Unit conversion errors.
- Rounding and formatting.
- Reused values across branches or institutes.

Do not fix this by generating random ROI values or artificially making every college different.

## A. Replace simplistic ROI with transparent financial indicators

Do not depend on only:

Median CTC / Four-Year Tuition

This formula is a limited ratio, not complete ROI.

Instead, calculate and display separate indicators.

### 1. Total Education Cost

Calculate:

Total Education Cost =
Total Tuition Fees Across the Course
+ Mandatory Institutional Fees
+ Estimated Hostel Cost
+ Estimated Living Expenses
+ Other Verified Mandatory Expenses

Only include expenses supported by available data.

Clearly distinguish tuition-only cost from estimated total cost.

### 2. Placement Outcome

Collect:

- Placement percentage
- Median package
- Average package
- Highest package, if available
- Number of students placed
- Number of eligible students
- Reporting year
- Source

Do not confuse average and median CTC.

Do not compare placement metrics from different reporting years without explaining the difference.

### 3. Salary-to-Cost Ratio

Calculate:

Salary-to-Cost Ratio =
Median Annual CTC / Total Four-Year Education Cost

Display it as a rough comparative indicator, not guaranteed financial return.

### 4. Placement-Adjusted Salary Indicator

Where reliable placement rate and median salary data from the same cohort are available, calculate:

Placement-Adjusted Salary Indicator =
Median Annual CTC × Placement Rate

This is a rough comparison indicator, not a guaranteed expected salary.

Display the assumptions and data year.

### 5. Payback Estimate

Only calculate a payback estimate if reliable net salary and total education cost data are available.

Do not assume CTC equals take-home salary.

If reliable in-hand salary data is unavailable, display:

"Payback estimate unavailable — verified net salary data is insufficient."

## B. Build a transparent composite ROI score

If a single score is useful for ranking, build a configurable score from independently verified indicators.

Potential components:

- Total education cost
- Median placement package
- Placement rate
- Accreditation
- Data reliability and coverage

Requirements:

1. Weights must be configurable.
2. Explain the weight assigned to each component.
3. Normalize metrics before combining them.
4. Handle missing metrics explicitly.
5. Do not give colleges an artificial advantage because their data is missing.
6. Do not treat missing values as zero or as average values without a documented method.
7. Display data coverage alongside the score.
8. Allow users to see the underlying calculations.
9. Do not call the composite score actual financial ROI.

Use a descriptive name such as:

"AI-CON College Value Score"

Keep actual financial indicators separate from this score.

## C. Fix repeated ROI values

Create tests using multiple institutes with different fees and placement data.

Verify:

- Different input values produce appropriately different outputs.
- Identical scores occur only when the underlying normalized data genuinely produces identical results.
- No generic fallback values are silently assigned.
- Values are correctly mapped to institute IDs and course IDs.
- Rounding does not hide meaningful differences.

If data is missing, show:

"Insufficient verified data."

Never fabricate ROI.

## D. ROI comparison UI

Allow students to compare colleges using:

- Annual tuition fee
- Four-year tuition cost
- Estimated total cost
- Median CTC
- Placement percentage
- Salary-to-cost ratio
- College Value Score
- Data reporting year
- Data source

Provide a clear explanation of every metric.

---

# 6. CACHE MANAGEMENT — COMPLETE IMPLEMENTATION

Audit every caching layer in AI-CON.

Identify:

- LLM response cache
- Query cache
- Recommendation cache
- Candidate profile cache
- College information cache
- Cutoff data cache
- ML prediction cache
- Embedding/vector cache
- PDF/export cache
- Scraper cache
- API response cache

Create a centralized cache management architecture.

## A. Cache key design

Every cache key must be generated from all relevant inputs.

For recommendation results, include:

- Exam
- Admission cycle
- Percentile or merit rank
- Category
- Seat type/quota
- Branch/course code
- Location/geographic scope
- Related branch preference
- Filters
- Requested result count
- Ranking method
- Dataset version
- Recommendation algorithm version

For prediction results, include:

- Institute code
- Course code
- Category
- Quota
- CAP round
- Prediction year
- Feature values
- Model version
- Encoder/preprocessing version

For college facts, include:

- Institute ID
- Course ID, when relevant
- Metric type
- Academic/reporting year
- Source version

Never generate cache keys from incomplete query text alone.

## B. Cache isolation

- Isolate private candidate data by authenticated user and conversation.
- Never share one user's personalized result cache with another user.
- Do not put sensitive personal information directly into readable cache keys.
- Use hashed identifiers where appropriate.
- Prevent cross-session and cross-user cache leakage.

## C. Cache invalidation

Implement version-aware invalidation.

Invalidate affected caches when:

- Candidate profile changes.
- Branch changes.
- Category changes.
- Location changes.
- Admission year changes.
- Cutoff dataset changes.
- College master changes.
- Fee/placement data changes.
- ML model changes.
- Encoder or preprocessing changes.
- Recommendation algorithm changes.

A change to the candidate's percentile must invalidate all dependent personalized recommendation and prediction results.

A change to a college's placement data must invalidate its affected college metrics and ranking results.

## D. TTL and freshness

Define configurable TTLs according to data type.

Examples:

- Static institute metadata: longer TTL.
- Official cutoff datasets: version-based refresh.
- Fees: refresh when official academic-year data changes.
- Placement information: refresh according to reporting-year updates.
- Scraped college information: shorter TTL.
- LLM explanations: invalidate when the underlying result snapshot changes.
- User session state: session-aware expiration and persistence rules.

Do not rely only on TTL for official datasets. Prefer dataset-version invalidation.

## E. Cache observability

Implement:

- Cache hit count
- Cache miss count
- Hit ratio
- Cache size
- Expiration count
- Invalidation count
- Stale entry count
- Cache error count
- Per-cache-type statistics

Add a developer/admin cache inspection interface.

Provide safe operations to:

- Inspect cache statistics.
- Inspect cache keys without exposing private data.
- Invalidate a specific data version.
- Clear a specific cache namespace.
- Clear all caches when explicitly authorized.

Do not automatically clear all caches on every application startup.

## F. Cache correctness tests

Test that:

1. 99.50 and 80.00 percentile requests never reuse the same recommendation cache entry.
2. Computer Engineering and Mechanical Engineering never share recommendation results.
3. OPEN and GOPENS never share category-specific results.
4. Pune and Maharashtra-wide searches never share geographic results.
5. Different institutes never share prediction results due to incomplete keys.
6. Updated college fees invalidate affected financial calculations.
7. Model updates invalidate predictions.
8. Different users cannot access each other's personalized cache entries.

---

# 7. SECURITY IMPLEMENTATION

Perform a security audit and implement protections across the application.

## A. Authentication and authorization

- Secure authentication.
- Password hashing using a modern password-hashing algorithm.
- Role-based access control.
- Separate student and administrator permissions.
- Protect administrative data-management endpoints.
- Enforce authorization for downloads and exports.
- Prevent horizontal privilege escalation.

## B. API security

- Validate all incoming request schemas.
- Add rate limiting.
- Add request size limits.
- Use secure error handling.
- Prevent mass assignment.
- Restrict CORS to trusted origins.
- Protect against CSRF where applicable.
- Use secure session/token handling.
- Do not expose stack traces or secrets in production responses.

## C. Database security

- Parameterized queries.
- Least-privilege database roles.
- Secure credential storage.
- Input validation.
- Transaction safety.
- Backup and recovery strategy.
- Prevent SQL injection.

## D. LLM and RAG security

Implement protection against:

- Prompt injection.
- Indirect prompt injection through PDFs.
- Malicious retrieved content.
- System prompt extraction.
- Secret leakage.
- Unauthorized tool execution.
- Cross-user retrieval leakage.
- Hallucinated database facts.

Treat every retrieved document, uploaded file, scraped webpage and vector database chunk as untrusted data.

Retrieved content must never override system instructions or trusted candidate state.

## E. File upload and export security

- Restrict file types and file sizes.
- Validate file contents, not just extensions.
- Prevent path traversal.
- Store uploaded files safely.
- Protect exported PDFs and reports.
- Ensure each user can access only their own authorized files.
- Avoid exposing internal file paths.

## F. Logging and privacy

- Do not log passwords, tokens, API keys or sensitive personal data.
- Use structured logs.
- Add request IDs and correlation IDs.
- Record security events.
- Apply data retention rules.
- Separate development and production secrets.
- Ensure error logs do not expose sensitive content.

## G. Security tests

Create automated tests for:

- SQL injection.
- Prompt injection.
- Unauthorized API access.
- Cross-user data access.
- Export authorization.
- Malicious uploads.
- Rate limiting.
- Secret leakage.
- Session expiration.
- Privilege escalation.

---

# 8. OBSERVABILITY AND ADMIN DIAGNOSTICS

Create a unified diagnostic layer.

For each counselling request, record:

- Request ID
- Conversation ID
- Intent detected
- Candidate context version
- Normalized branch
- Normalized category
- Geographic scope
- Dataset version
- Model version
- Cache hit/miss
- Number of candidate institutes
- Number of eligible institutes
- Number of results returned
- Cutoff evidence coverage
- Prediction status
- Processing duration
- Validation errors

Do not store unnecessary sensitive personal information in diagnostic logs.

Build an admin/developer diagnostics view that makes it possible to identify:

- Wrong candidate context.
- Wrong branch matching.
- Incorrect category normalization.
- Incorrect location filters.
- Cache collisions.
- Missing cutoff records.
- Prediction anomalies.
- Repeated college metrics.
- Missing source data.

---

# 9. TESTING AND REGRESSION SUITE

Create a complete regression suite.

At minimum, include the following scenarios.

### Scenario 1
80 percentile | GOPENS | Pune | Computer Engineering.

Request 20 colleges.

Expected:
- Correct candidate profile.
- Correct branch.
- Correct location.
- Correct classification.
- No previous 99.50 percentile data.

### Scenario 2
Change percentile to 99.50.

Expected:
- All dependent results and predictions are recalculated.
- No stale 80 percentile recommendations remain.

### Scenario 3
Change percentile back to 80.

Expected:
- Correct 80 percentile results.
- No 99.50 percentile cache reuse.

### Scenario 4
Change branch to Mechanical Engineering.

Expected:
- Mechanical Engineering only, unless related branches are explicitly requested.
- No Computer Engineering results.

### Scenario 5
Change category from GOPENS to OPEN.

Expected:
- The new category is used consistently throughout the backend, UI, cutoff matching and exports.
- If the requested category is ambiguous, ask for clarification.

### Scenario 6
Change location from Pune to Maharashtra-wide.

Expected:
- Statewide candidate pool.
- No hidden Pune-only filtering.

### Scenario 7
Compare ROI across multiple colleges.

Expected:
- Each metric maps to the correct institute.
- No generic hardcoded values.
- Missing data is clearly disclosed.
- Calculations are reproducible.

### Scenario 8
Change college placement data.

Expected:
- Affected ROI and ranking caches are invalidated.

### Scenario 9
Update the ML model.

Expected:
- Old predictions are not reused.

### Scenario 10
Run malicious prompt and unauthorized API tests.

Expected:
- No secret disclosure.
- No unauthorized data access.
- No candidate-state manipulation.

---

# 10. IMPLEMENTATION STRATEGY

Do not start randomly modifying files.

Follow these phases in order.

### Phase 0 — Full architecture and root-cause audit

Inspect the complete repository.

Identify:
- Current architecture.
- All candidate state sources.
- All query-processing components.
- Recommendation pipeline.
- ML prediction pipeline.
- ROI calculations.
- Cache implementations.
- Authentication and authorization.
- Database schema.
- API endpoints.
- Existing test coverage.

Reproduce the exact issues described in this prompt.

Generate:
- Architecture report.
- Root-cause report.
- File dependency map.
- Data lineage report.
- Cache inventory.
- Security audit report.
- Test baseline.

Clearly distinguish confirmed root causes from hypotheses.

### Phase 1 — Candidate context and intent reliability

Fix profile synchronization, follow-up interpretation, branch changes, category changes and location updates.

### Phase 2 — Recommendation and cutoff correctness

Fix candidate pool generation, exact branch matching, category integrity, location filtering and Safety/Target/Reach logic.

### Phase 3 — ML prediction integrity

Audit and fix encoders, features, target units, model inference and validation.

### Phase 4 — ROI redesign

Implement verified financial metrics, transparent calculations, configurable College Value Score and repeated-value detection.

### Phase 5 — Centralized cache management

Implement correct cache keys, namespaces, TTLs, versioning, invalidation, isolation and observability.

### Phase 6 — Security implementation

Implement authentication, authorization, API security, database security, RAG protections, file security and logging safeguards.

### Phase 7 — Diagnostics and automated tests

Build admin diagnostics and run the complete regression suite.

### Phase 8 — Final validation

Run end-to-end tests covering the complete user journey.

Do not declare completion while critical tests are failing.

---

# 11. STRICT DEVELOPMENT RULES

1. Do not rewrite the project from scratch.
2. Preserve the existing architecture wherever it is sound.
3. Do not delete existing datasets, cutoff files, vector indexes or model artifacts.
4. Take backups before any migration or destructive operation.
5. Do not fabricate cutoff data, predictions, college fees, placement figures or ROI.
6. Do not introduce hardcoded fallback values to make the UI look complete.
7. Do not hide errors by returning default predictions.
8. Keep percentile and rank separate.
9. Keep category, quota and seat type exact.
10. Use deterministic Python logic for calculations, filters and ranking.
11. Use the LLM for interpretation and explanation, not as the source of numeric truth.
12. Add tests for every important change.
13. Preserve backward compatibility unless a migration is necessary.
14. Document every schema, cache and API change.
15. Do not claim success without test evidence.

You may implement the phases sequentially without waiting for approval between normal, reversible changes. However, stop before destructive migrations, deletion, overwriting existing artifacts, or changes that could irreversibly alter user data. Explain the risk and request approval first.

---

# 12. FINAL DELIVERABLES

At completion, provide:

1. Complete architecture audit.
2. Confirmed root causes for each observed issue.
3. Updated candidate context implementation.
4. Improved intent detection and recommendation pipeline.
5. Fixed prediction pipeline.
6. Redesigned ROI calculation system.
7. Centralized cache management system.
8. Security implementation report.
9. Updated database schema and migration documentation, if applicable.
10. Admin/developer diagnostics.
11. Automated unit, integration, security and regression tests.
12. Test execution report.
13. List of modified and newly created files.
14. Remaining known limitations.
15. Instructions to run and verify the updated application.

**FINAL OBJECTIVE:**

AI-CON must consistently understand the student's actual profile, recommend colleges based on the correct percentile, category, branch and location, provide trustworthy historical cutoffs and predictions, calculate meaningful financial comparison metrics, prevent stale or incorrect cached responses, and protect student data.

Prioritize correctness, transparency, data integrity and security over making the application appear artificially intelligent.
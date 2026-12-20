# Admiro — AI College & Career Guide for Maharashtra Engineering Admissions

Admiro helps students and parents through MHT-CET / CAP engineering admissions. It answers questions from
**official CAP cutoff records and FRA/NIRF data**. It does not invent numbers and never promises admission.

The project has three parts:

| Part | Folder | Tech |
|---|---|---|
| Backend API + AI chatbot | `scripts/`, `admiro_backend/` | Python 3.11, FastAPI, ChromaDB, scikit-learn, optional local LLM (Ollama) |
| Website | `admiro-web/` | React + Vite + Tailwind (served by the API in production) |
| Mobile app | `admiro-app/` | Expo / React Native (Android, iOS, web) |

For deploying it publicly, see **[DEPLOYMENT.md](DEPLOYMENT.md)**.

---

## Features

### For students and parents
- **AI admission counsellor (chat):** ask in plain English, for example "Pune Computer colleges for 92 percentile OBC",
  "COEP vs PICT", "Explain freeze/float/slide". Every answer comes from verified records and cites its sources.
  - College shortlists split into **Reach / Target / Safety**, based on historical cutoffs and an ML cutoff forecast
  - Multi-year cutoff trends, round-by-round comparison, ROI and placement ranking
  - Downloadable **PDF shortlist report**
  - Remembers context across follow-up questions. Logged-in users get answers personalised to their profile.
  - Live progress while it works (`/api/chat/stream`, Server-Sent Events)
- **College search and details:** search by branch, category, percentile and location. Each college page shows
  cutoffs, fees (FRA), placements (NIRF) and NAAC grade.
- **Compare colleges:** up to 10 side by side.
- **CAP option-form auditor:** flags auto-freeze risks, preference inversions and missing safe options in a drafted option form.
- **Onboarding and stream recommendation:** marks, interests and an aptitude quiz suggest a stream.
- **Admission journey:** official CET Cell events (each with its source link and last-verified time), a personal
  checklist, a documents list and notifications.
- **Parents page:** guidance written for parents.
- **Accounts and privacy (DPDP Act):** sign-up with consent, login, password reset, "log out everywhere",
  export all my data (`GET /api/auth/me/export`) and delete my account (`DELETE /api/auth/me`). Guests can use
  the chat without an account, and nothing a guest types is stored against them.

### Chatbot safety guardrails (`admiro_backend/services/chat/guardrails.py`)
- **Input:** blocks prompt-injection and jailbreak attempts, and refuses malpractice (fake certificates, bribery,
  paper leaks, proxy candidates). Redirects off-topic requests and abuse. Masks Aadhaar, PAN, phone, email, card,
  bank and password details before anything is stored, logged or sent to the AI.
- **Crisis support:** messages about self-harm get an immediate, caring reply with helplines (Tele-MANAS 14416, iCall, 112).
- **Output:** stops the AI from revealing its instructions. If an AI answer quotes cutoffs or fees that aren't in the
  verified evidence, it's rejected and the verified records are shown instead. Rewrites "guaranteed admission"
  claims, and strips unsafe HTML and links.

### Platform
Security headers and CSP, rate limiting (Redis), JWT access and refresh tokens with rotation and revocation,
roles (student / parent / counselor / admin), audit log, Prometheus metrics, structured JSON logs, health and
readiness probes, Docker, Kubernetes manifests and CI.

---

## Run it locally

### Prerequisites
- Python **3.11**
- Node.js **20** (only for the website and mobile app)
- Optional: [Ollama](https://ollama.com) with `ollama pull qwen2.5:7b` to let an LLM write the answers.
  Without it, the chatbot runs in **evidence-only mode**: it gives the same verified facts as formatted answers.

### 1. Backend API (port 8000)
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install --index-url https://download.pytorch.org/whl/cpu -c constraints.txt torch
pip install -c constraints.txt -r requirements.txt

cp .env.example .env            # keeps ENVIRONMENT=development for local use
python scripts/api_server.py    # http://localhost:8000  (API docs: http://localhost:8000/docs)
```
Locally it uses SQLite (`admiro_app.db`) and an in-memory cache, so you don't need Postgres or Redis.
`ENVIRONMENT=development` must be set explicitly. If it isn't set, the app assumes **production** and refuses to start
without a `JWT_SECRET`.

### 2. Website (port 5173)
```bash
cd admiro-web
npm install
npm run dev                     # http://localhost:5173 (forwards /api to localhost:8000)
```
Production build: `npm run build`. The API then serves `admiro-web/dist` at `http://localhost:8000`.

### 3. Mobile app (Expo)
```bash
cd admiro-app
npm install
npx expo start                  # scan the QR code with Expo Go, or press w for the web version
```
On a real phone over Wi-Fi, if the app can't find the backend, open **Profile → FastAPI Server URL** and enter
`http://<your-PC-LAN-IP>:8000`. You can also set `EXPO_PUBLIC_API_URL` before starting Expo.

### 4. Everything in Docker (API + Postgres + Redis)
```bash
cp .env.example .env
docker compose up --build                 # API on :8000
docker compose --profile edge up --build  # also Nginx on :80
```

### Tests
```bash
python -m unittest discover -s tests -p "test_*.py"     # backend (set ENVIRONMENT=test)
cd admiro-web && npm run build                            # web typecheck + build
```

---

## Admin panel (super admin)

The website has an admin panel at **`/admin`**: users, feature switches, stop app (maintenance), app versions,
announcements, chat quality, data status, audit log and an admin team. It has its own login (`admin.admiro`, with
two-step login). **Full guide: [docs/ADMIN.md](docs/ADMIN.md)**, including Google login setup.

```bash
python scripts/manage_admins.py create-super     # set the super admin password (asked on screen, never stored in git)
```

### Older admin API (student accounts with the `admin` role)

These endpoints still work. They need a student account with the `admin` role, which you call with a tool such as `curl`,
Postman or the built-in API docs page.

### Step 1: make an account admin
Roles are **never** granted based on an email address, because sign-up doesn't verify email ownership. Instead:

1. Register a normal account in the website or app.
2. On the server (or locally), run:
   ```bash
   python scripts/manage_roles.py promote you@example.com    # make admin
   python scripts/manage_roles.py list                       # see all admins / counsellors
   python scripts/manage_roles.py demote you@example.com     # remove admin
   ```
   In Docker: `docker compose exec api python scripts/manage_roles.py promote you@example.com`
   Alternatively, put the account's user id in the `ADMIN_USER_IDS` environment variable.
3. **Log in again.** The role is included in the login token.

### Step 2: get an admin token
```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"YourPassword1"}'
# copy "access_token" from the response (valid 30 minutes)
```

### Step 3: use the admin endpoints
| Endpoint | What it does |
|---|---|
| `GET  /api/admin/stats` | User count, database type, schema version, cache stats |
| `POST /api/admin/cache/invalidate` `{"prefix": "v2.3:cutoff:"}` | Clear cached results (for example after loading a new CAP round). Omit `prefix` to clear everything. |
| `POST /api/admin/users/{user_id}/role` `{"role": "counselor"}` | Change a user's role (`student`, `parent`, `counselor`, `admin`). The user is logged out. |
| `POST /api/journey/admin/events` | Add or update an official admission event (the source must be an official https URL) |
| `GET  /metrics` | Prometheus metrics (needs `Authorization: Bearer <METRICS_TOKEN>` when that is set) |

```bash
curl -H "Authorization: Bearer <access_token>" http://localhost:8000/api/admin/stats
```

**Easiest locally:** open `http://localhost:8000/docs`, click **Authorize**, paste the access token, and try any
endpoint from the browser. The docs page is off in production unless you set `DOCS_ENABLED=true`.

All admin actions are recorded in the `audit_events` table.

---

## Project layout
```
scripts/api_server.py        FastAPI app entry point (production: gunicorn scripts.api_server:app)
scripts/agents/              Chat pipeline: orchestrator, cutoff agent, college info (vector) agent, resolver
scripts/*.py                 Recommendation, ROI, popularity, forecasting, PDF, DB, cache, data/ML tooling
admiro_backend/                Config, security, middleware, API routes, services (auth, chat + guardrails, journey…)
admiro-web/                    Website        admiro-app/   Mobile app
cutoffs/  data/  vector_index/  model_artifacts/   Data, search index and ML models used at runtime
training_data/               Datasets used by scripts/train_model.py and scripts/train_v2_model.py (retraining only)
deploy/                      Nginx and Kubernetes configs     tests/   Automated tests
```

### Useful scripts
| Command | Purpose |
|---|---|
| `python scripts/manage_admins.py …` | Super admin password, 2FA reset, unlock (admin panel) |
| `python scripts/manage_roles.py …` | Grant or revoke admin and other roles |
| `python scripts/backup_db.py` | Back up the database (SQLite or Postgres), with verification and retention |
| `python scripts/journey_refresh.py --year 2026-27` | Pull official CAP notices from the CET Cell site into the Journey page |
| `python scripts/build_vector_index.py …` | Rebuild the college search index |
| `python scripts/train_model.py` / `train_v2_model.py` | Retrain the cutoff prediction models |
| `python scripts/validate_dataset.py` / `validate_cutoffs.py` | Validate the college and cutoff datasets |

---

*Decision-support only. Admissions are decided by the State CET Cell CAP process; always confirm with official sources.*

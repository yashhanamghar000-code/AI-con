# Admiro — project memory for Claude

## Name and domain
- The product is called **Admiro** (it was formerly "Neev" / "Neev AI"; that name is retired and must not
  appear anywhere: code, UI strings in en/mr/hi, prompts, answers, PDFs, docs, deploy files, storage keys).
- Use "Admiro" in Latin script in every language (also in Marathi and Hindi strings).
- Domain: **admiro.live** — registered, **not deployed yet**. Deployment configs and docs already use it
  (`.env.production.example`, `deploy/k8s`, `DEPLOYMENT.md`); going live is a later step.

## Logo
- The logo is an "A" wearing a graduation cap with a yellow tassel (olive A, dark-green cap; on dark
  backgrounds a mint A and cream cap). Sources are in `brand/`; the web mark is `LogoMark` in
  `admiro-web/src/components/brand/Logo.tsx`; app icons and `logo.png` / `logo-dark.png` are in `admiro-app/assets/images/`.

## Team
- Two people work on Admiro together: the repository owner and **Om** (team member). Keep commit
  messages, docs and run steps clear for both; both pull from and push to the `dev-v1` branch.

## Layout
- `admiro_backend/` — FastAPI backend package (DI in `admiro_backend/container.py`); entry `scripts/api_server.py`.
- `scripts/agents/orchestrator.py` — chat answer pipeline (and the LLM system prompt).
- `admiro-web/` — React + Vite website. `admiro-app/` — Expo (React Native) mobile app.
  Keep the two apps separate on the same backend.
- `admiro-web/src/lib/strings.ts` and `admiro-app/lib/strings.ts` must stay identical (a test enforces it;
  edit the web copy, then copy it to the app).

## Rules
- Chat answers use StructuredAnswer format 2.0; only additive changes.
- Never fabricate data; answers come from official CET Cell / CAP / FRA records.
- No fake profiles or shared "guest" user; no `/api/chat/history` call without a token.
- Tests: `ENVIRONMENT=test RATE_LIMIT_ENABLED=false python -m pytest tests/ -q`, then `ruff check .`.

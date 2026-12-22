# Deploying Admiro publicly

> **Domain:** `admiro.live` is registered but **not deployed yet**. The commands below use it; point its DNS at your
> server (or Fly.io / Cloudflare) when you go live.

This guide has three parts: what you need before going live (§1), where each piece can run for free (§2), and
step-by-step instructions for the two recommended free setups (§3–§4). It ends with how to operate it once it's
live (§5–§7).

> Free-tier limits change often. Check each provider's current limits when you sign up.

---

## 1. Checklist before going public

### Must do
- [ ] **Generate secrets** and keep them out of git:
  - `JWT_SECRET`: `openssl rand -hex 32` (the app refuses to start in production without one of at least 32 characters)
  - `POSTGRES_PASSWORD` (if you run Postgres yourself) and `METRICS_TOKEN` (`openssl rand -hex 16`)
- [ ] **Leave `ENVIRONMENT=production`.** That's also the default when it isn't set. Never deploy with `development` or
  `test`: those modes turn on demo logins, open API docs, and show password-reset tokens in API responses.
  Note that `docker-compose.yml` reads `.env`, and `.env.example` sets `development`, so change it in your server's `.env`.
- [ ] **Set the public URLs:** `PUBLIC_APP_URL=https://admiro.live`, `CORS_ORIGINS=https://admiro.live`,
  `TRUSTED_HOSTS=admiro.live`. Keep `DOCS_ENABLED=false`.
- [ ] **Proxy settings.** If Nginx or Cloudflare sits in front of the app, set `TRUST_PROXY_HEADERS=true` and
  `TRUSTED_PROXY_HOPS` = the number of proxies you run (Nginx only = 1; Cloudflare → Nginx = 2).
  **Block port 8000 in the firewall** so the internet can only reach Nginx (80/443). Otherwise users could fake
  their IP address and bypass rate limits.
- [ ] **HTTPS.** Use Cloudflare (free) in front, or Let's Encrypt on the server. Then set `ENABLE_HSTS=true`.
- [ ] **Postgres** (`DATABASE_URL`) and **Redis** (`REDIS_URL`). Without Redis, rate limits and logouts only apply
  within a single worker process.
- [ ] **Email (SMTP).** Without it, password-reset emails are only written to the log, so users can't reset passwords.
- [ ] **Set the admin login.** Put `ADMIN_EMAIL=admin@admiro.live` and `ADMIN_PASSWORD_HASH` (from
  `python scripts/manage_admins.py hash`) in the server's secrets, restart, open `https://admiro.live/admin`, log in
  and set up two-step login (see docs/ADMIN.md). Student accounts can never be admins.
- [ ] **Google login (optional).** Create the OAuth client IDs and set `GOOGLE_WEB_CLIENT_ID` / `GOOGLE_ANDROID_CLIENT_ID` /
  `GOOGLE_IOS_CLIENT_ID` (docs/ADMIN.md §3). The server must reach `www.googleapis.com`.
- [ ] **Backups.** Schedule `python scripts/backup_db.py` nightly (§6), or turn on your database provider's backups.
- [ ] **Mobile app:** build it with `EXPO_PUBLIC_API_URL=https://admiro.live` (it must be HTTPS).
- [ ] **Privacy Policy and Terms pages.** These are required under India's DPDP Act because you collect student data.
  They don't exist yet: write them and link them from sign-up and the site footer.
- [ ] **Smoke test after deploying:** `curl https://admiro.live/api/health` and `curl https://admiro.live/api/ready`,
  then register, log in, ask the chatbot something, and download a PDF.

### Strongly recommended (known open issues from the security review)
- [ ] **The chatbot is easy to overload.** Each worker answers one chat at a time and waits up to 60 seconds, so a
  few heavy users can slow it down for everyone. Lower `RATE_LIMIT_CHAT_PER_MIN` (for example to 8), add a
  Cloudflare rate-limit rule on `/api/chat`, and raise `WEB_CONCURRENCY` if you have the RAM (about 1.5 GB per worker).
- [ ] **Shorten access tokens** with `ACCESS_TOKEN_MINUTES=15`. An access token keeps working until it expires,
  even after a logout-everywhere, password reset or role change.
- [ ] **Clean up old guest chat sessions** weekly. They are never deleted automatically (§6).
- [ ] **Email verification on sign-up** and **per-account login lockout** aren't implemented yet. Until they are,
  rely on the auth rate limit (`RATE_LIMIT_AUTH_PER_MIN=10`) plus Cloudflare.
- [ ] **Login tokens are stored without encryption on the device.** The web app uses `localStorage` and the mobile
  app uses `AsyncStorage`. Plan a move to httpOnly cookies on the web and `expo-secure-store` on mobile.
- [ ] **PDF report links work without logging in** for 24 hours. Tell users not to share them, or lower `REPORT_TTL_SECONDS`.
- [ ] **Error tracking and uptime:** set `SENTRY_DSN` and add an uptime monitor on `/api/health` (§2).

---

## 2. Where to run each piece for free

Memory is the main limit. The API loads an embedding model, the search index and ML models, so it needs
**about 1.5 GB of RAM per worker and at least 2 GB in total**. Free plans with 512 MB (Render free, Koyeb free) are too small.

| Piece | Free option (recommended first) | Notes |
|---|---|---|
| **Backend API + website** | **Oracle Cloud "Always Free"** ARM VM (up to 4 cores / 24 GB RAM) | Best fit. Runs the whole Docker stack, including Postgres, Redis and Nginx. Needs a card for verification. Free ARM capacity is sometimes unavailable in a region, so try another region or retry. |
| | **Hugging Face Spaces** (Docker, free CPU: 2 vCPU / 16 GB RAM) | No server to manage. Sleeps when idle (slow first request after that) and its disk is wiped on restart, so you need an external Postgres + Redis. |
| | Google Cloud Run (free monthly allowance) | Works, but needs a billing account, and the slow cold starts (model loading) hurt. |
| **Website only** (if hosted separately) | **Cloudflare Pages** (unlimited bandwidth) | Build `admiro-web` with `VITE_API_BASE=https://api.admiro.live` and add the Pages URL to `CORS_ORIGINS`. Vercel and Netlify also work (Vercel's free plan is for non-commercial use only). The simplest option is to skip this: the API already serves the website from the same domain. |
| **PostgreSQL** | Self-hosted on the Oracle VM (in `docker-compose.yml`) · **Neon** free · **Supabase** free | Use `?sslmode=require` for hosted databases. Supabase pauses inactive free projects. |
| **Redis** | Self-hosted on the Oracle VM (in compose) · **Upstash** free | Upstash URLs start with `rediss://`. |
| **Domain + HTTPS + CDN + firewall** | **Cloudflare** free plan (DNS, TLS, caching, DDoS protection, basic rate limiting) | A real domain usually costs about ₹500–1,000 a year. Free alternatives: `*.pages.dev`, `*.hf.space`, or DuckDNS for a VM's IP. |
| **Email** | **Brevo** (about 300 emails/day free) · **Resend** free | Set `SMTP_HOST`, `SMTP_PORT=587`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`. |
| **LLM (optional)** | **Ollama** on the Oracle VM (`ollama pull qwen2.5:7b`, `OLLAMA_URL=http://host:11434`) | A 7B model on CPU is slow and can hit the 60 s chat timeout. Without an LLM the bot still works in evidence-only mode, so leave it off at launch. The model name is fixed to `qwen2.5:7b` in `admiro_backend/services/chat/chat_service.py`. |
| **Mobile app** | **Expo EAS Build** (free monthly builds) · share the Android APK directly | Play Store costs $25 once; Apple App Store costs $99 a year (no free option). |
| **CI + container registry** | **GitHub Actions** + **GHCR** | Already set up in `.github/workflows/ci.yml` (tests, build, vulnerability scan, push image on `main`). |
| **Error tracking** | **Sentry** free developer plan | Set `SENTRY_DSN`. |
| **Metrics and dashboards** | **Grafana Cloud** free | Scrape `/metrics` using `METRICS_TOKEN`. |
| **Uptime alerts** | **UptimeRobot** free | Monitor `https://admiro.live/api/health` every 5 minutes. |
| **Off-site backups** | **Cloudflare R2** free tier · **Backblaze B2** free 10 GB | `backup_db.py` uploads to S3-compatible storage when `BACKUP_S3_BUCKET` is set. |

### Recommended free setups
- **Setup A (most reliable, all free):** Oracle Always Free VM running everything + Cloudflare in front + Brevo
  email + Sentry + UptimeRobot. Instructions in §3.
- **Setup B (no server to manage):** Hugging Face Space (API + website) + Neon (Postgres) + Upstash (Redis) +
  Brevo. Instructions in §4.

---

## 3. Setup A: Oracle Cloud Always Free VM

1. **Create the VM.** In the Oracle Cloud console: Compute → Instance → shape **VM.Standard.A1.Flex** (for example
   2–4 cores, 12–24 GB RAM), Ubuntu 22.04 or later. Add your SSH key.
2. **Open only ports 80 and 443.** Add them to the VCN security list, then on the VM:
   ```bash
   sudo iptables -I INPUT -p tcp -m multiport --dports 80,443 -j ACCEPT && sudo netfilter-persistent save
   ```
   Do **not** open 8000.
3. **Install Docker:**
   ```bash
   curl -fsSL https://get.docker.com | sh && sudo usermod -aG docker $USER && newgrp docker
   ```
4. **Get the code and configure it:**
   ```bash
   git clone <your-repo-url> admiro && cd admiro
   cp .env.production.example .env
   nano .env
   ```
   Fill in `JWT_SECRET`, `METRICS_TOKEN`, `PUBLIC_APP_URL`, `CORS_ORIGINS`, `TRUSTED_HOSTS` and the SMTP settings.
   Set `TRUSTED_PROXY_HOPS=2` if Cloudflare will be in front of Nginx. Remove the `DATABASE_URL` and `REDIS_URL`
   lines, because compose provides them. Then add `POSTGRES_PASSWORD=<strong password>`.
5. **Port 8000 stays private.** `docker-compose.yml` already binds the API to `127.0.0.1:8000`, so only Nginx is public.
6. **Start the stack:**
   ```bash
   docker compose --profile edge up -d --build     # API + Postgres + Redis + Nginx on :80
   docker compose ps && curl -fsS localhost/api/ready
   ```
   The first build takes a while (PyTorch and the embedding model).
7. **Set up the domain and HTTPS with Cloudflare.** Add your domain to Cloudflare, create an `A` record pointing to the VM's
   public IP (proxied, orange cloud), and set SSL/TLS mode to **Flexible**. Flexible means Cloudflare uses HTTPS with
   visitors but plain HTTP to your Nginx. For end-to-end HTTPS, install a Cloudflare Origin Certificate in Nginx and
   use **Full (strict)**. Then set `ENABLE_HSTS=true` and run `docker compose up -d`.
8. **Set the admin login:** run `docker compose exec api python scripts/manage_admins.py hash`, put
   `ADMIN_EMAIL` and `ADMIN_PASSWORD_HASH` in the server's `.env`, then `docker compose up -d` and
   `docker compose exec api python scripts/manage_admins.py check`.
9. **Set up backups and cleanup** (§6) with `crontab -e`.
10. **Deploy updates:**
    ```bash
    git pull && docker compose --profile edge up -d --build
    ```

## 4. Setup B: Hugging Face Space + Neon + Upstash

1. **Database and cache.** Create a free **Neon** Postgres database and copy its connection string (with `?sslmode=require`).
   Create a free **Upstash** Redis database and copy its `rediss://` URL.
2. **Create the Space.** On huggingface.co: New Space → SDK **Docker** → hardware **CPU basic (free)**. Make it private
   if you prefer.
3. **Push this repo to the Space.** The Space's own README needs this header so Hugging Face routes traffic to port 8000:
   ```yaml
   ---
   title: Admiro
   sdk: docker
   app_port: 8000
   ---
   ```
   Spaces reject files over 10 MB unless they use Git LFS. Track large data and model files with `git lfs track`
   before pushing.
4. **Add the settings.** In Space Settings → *Variables and secrets*, add `JWT_SECRET`, `DATABASE_URL`, `REDIS_URL`,
   `METRICS_TOKEN`, `PUBLIC_APP_URL=https://<user>-<space>.hf.space`, `CORS_ORIGINS` (same value),
   `TRUSTED_HOSTS=<user>-<space>.hf.space`, `TRUST_PROXY_HEADERS=true`, `TRUSTED_PROXY_HOPS=1` and the SMTP settings.
5. **Set the admin login.** On your own machine run `python scripts/manage_admins.py hash`, then add
   `ADMIN_EMAIL` and `ADMIN_PASSWORD_HASH` as Space secrets and restart the Space.
6. **Know the limits.** The Space sleeps when idle and wakes on the next visit, which takes about a minute.
   Data is safe because it lives in Neon.

---

## 5. Kubernetes (when you outgrow one server)
Manifests are in `deploy/k8s/`. They expect managed Postgres and Redis, with their URLs in the `admiro-secrets` Secret.
```bash
kubectl apply -f deploy/k8s/00-namespace-config.yaml
kubectl -n admiro create secret generic admiro-secrets --from-env-file=.env.production
kubectl apply -f deploy/k8s/10-api.yaml -f deploy/k8s/20-ingress.yaml
kubectl -n admiro rollout status deploy/admiro-api
# deploy a new image / roll back
kubectl -n admiro set image deploy/admiro-api api=ghcr.io/<owner>/admiro-api:<sha>
kubectl -n admiro rollout undo deploy/admiro-api
```
Rolling updates have zero downtime: `maxUnavailable: 0`, a readiness gate on `/api/ready`, and graceful draining of
in-flight chats. Database migrations run automatically at startup and only add things (tables, columns), so rolling
back to the previous image is safe.

---

## 6. Running it: backups, cleanup, monitoring

**Nightly backup** (cron on the VM):
```cron
0 2 * * * cd /home/ubuntu/admiro && docker compose exec -T api python scripts/backup_db.py --keep-days 14 >> backup.log 2>&1
```
For off-site copies, set `BACKUP_S3_BUCKET` and S3-compatible credentials (Cloudflare R2, Backblaze B2).
Test a restore once a month: `pg_restore --clean --no-owner -d "$DATABASE_URL" admiro-pg-<stamp>.dump`.

**Weekly cleanup of old guest sessions** (Postgres):
```cron
0 3 * * 0 cd /home/ubuntu/admiro && docker compose exec -T postgres psql -U admiro -d admiro -c "DELETE FROM conversation_sessions WHERE session_id LIKE 'anon:%' AND updated_at < NOW() - INTERVAL '7 days';"
```

**Health and monitoring**
| What | Where |
|---|---|
| Liveness / readiness | `GET /api/health`, `GET /api/ready` (returns 503 if the database or cache is down) |
| Metrics | `GET /metrics` with `Authorization: Bearer $METRICS_TOKEN`. Watch `admiro_http_requests_total`, `admiro_chat_requests_total{status="timeout"}`, `admiro_rate_limited_total` and `admiro_guardrail_events_total` |
| Logs | `docker compose logs -f api`. Logs are JSON, and every line has a `request_id`, which users also see in error messages |
| Errors | Sentry (when `SENTRY_DSN` is set) |

Suggested alerts: more than 2 % of responses are 5xx for 10 minutes; chat p95 above 10 s; more than 2 % chat timeouts;
a spike in `admiro_rate_limited_total` (abuse).

---

## 7. When something goes wrong

| Situation | What to do |
|---|---|
| **5xx errors after a deploy** | Roll back first (previous image / `git checkout <previous> && docker compose up -d --build`), then investigate using Sentry and the logs. |
| **`/api/ready` returns 503** | If the database check fails, check Postgres and its connection count (`DB_POOL_MAX` × workers must stay under the database's limit). If the cache check fails, check Redis; the API keeps running with weaker limits. |
| **Chat timeouts rising** | The server's CPU is saturated. Add workers or RAM (`WEB_CONCURRENCY`), lower `RATE_LIMIT_CHAT_PER_MIN`, and check Ollama if it's enabled. |
| **Brute-force logins** | Look for `login_failed` rows in `audit_events`. Lower `RATE_LIMIT_AUTH_PER_MIN` and block the IPs in Cloudflare. |
| **`JWT_SECRET` leaked** | Replace it and restart. Every session is invalidated and everyone logs in again. Then check `audit_events`. |
| **A user asks for their data to be deleted** | Users can do it themselves with `DELETE /api/auth/me`. For email requests, verify the person's identity first, then delete the account. |
| **Revoking an admin** | `python scripts/manage_roles.py demote <email>` (logs them out). |
| **New CAP cutoff data released** | Update the data, redeploy, then call `POST /api/admin/cache/invalidate` with the cutoff prefix (README → Admin portal). |

# Neev API — Operations Runbook

For on-call engineers. Covers deploys, rollbacks, backups/DR, and the incidents most likely to happen.

## 1. Service map

| Component | Where | Health signal |
| :--- | :--- | :--- |
| API (FastAPI + Gunicorn/Uvicorn workers) | container / k8s `neev-api` | `GET /api/health` (liveness), `GET /api/ready` (DB + Redis) |
| PostgreSQL | managed (RDS / Cloud SQL / Neon) | `/api/ready` → `checks.database` |
| Redis (rate limits, token revocation, PDF reports, cache) | managed | `/api/ready` → `checks.cache`, `cache_backend` |
| Metrics | `GET /metrics` (Bearer `METRICS_TOKEN`) | Prometheus scrape |
| Errors | Sentry (`SENTRY_DSN`) | alert on new issue / spike |
| Logs | stdout JSON, one line per event, every line has `request_id` | search by `request_id` from a user's error message |

Every API error body contains `error.request_id`; the same id is in the `X-Request-ID` response header and every log line for that request. Ask users for it.

## 2. Targets (SLOs) and alerts

| SLO | Target | Alert when (Prometheus) |
| :--- | :--- | :--- |
| Availability | 99.5 % monthly | `sum(rate(neev_http_requests_total{status=~"5.."}[5m])) / sum(rate(neev_http_requests_total[5m])) > 0.02` for 10m |
| Search latency | p95 < 300 ms | `histogram_quantile(0.95, sum by (le) (rate(neev_http_request_duration_seconds_bucket{route="/api/colleges/search"}[5m]))) > 0.3` |
| Chat latency | p95 < 10 s | same on `neev_chat_duration_seconds` > 10 |
| Chat failures | < 2 % | `rate(neev_chat_requests_total{status=~"error|timeout"}[10m])` share > 0.02 |
| Abuse | — | `rate(neev_rate_limited_total[5m]) > 5` (investigate source IPs in logs) |

Plus an external uptime check on `https://<domain>/api/health` every minute.

## 3. Deploy & rollback

* CI (`.github/workflows/ci.yml`) runs lint, tests, web/mobile typecheck, Docker build and a Trivy scan; on `main` it pushes `ghcr.io/<owner>/neev-api:<sha>`.
* Deploy: `kubectl -n neev set image deploy/neev-api api=ghcr.io/<owner>/neev-api:<sha> && kubectl -n neev rollout status deploy/neev-api`.
* Rollback: `kubectl -n neev rollout undo deploy/neev-api`.
* Zero downtime: `maxUnavailable: 0`, readiness gate on `/api/ready`, `preStop` sleep 10s, Gunicorn `graceful_timeout` 30s drains in-flight chats on SIGTERM.
* **DB migrations** run automatically at startup (`scripts/db.py` → `MIGRATIONS`). They are additive only (new tables/columns/indexes), so the previous image keeps working against the new schema and rollback is safe. Never ship a destructive migration in the same release as the code that stops using a column.

## 4. Backups & disaster recovery

| Item | Policy |
| :--- | :--- |
| RPO (max data loss) | 24 h with nightly dumps; ≤ 5 min with managed-Postgres PITR enabled (recommended) |
| RTO (time to restore) | 1 h |
| Backups | Managed automated snapshots (7–35 days) **plus** nightly `python scripts/backup_db.py` (custom-format `pg_dump`, verified, uploaded to S3 with `BACKUP_S3_BUCKET`, 14-day local retention) |
| Redis | Not a source of truth. Losing it logs everyone out early and invalidates PDF report links; no data loss. |
| Cutoff data / vector index / models | Baked into the image from git + the artifact store; rebuild the image to restore. |

**Restore drill (monthly, on staging):**
1. `pg_restore --clean --no-owner -d "$STAGING_DATABASE_URL" neev-pg-<stamp>.dump`
2. Deploy the current image to staging, confirm `/api/ready` is `ready` and `schema_version` in `GET /api/admin/stats` matches production.
3. Log in as a test user and load chat history. Record the time taken against the RTO.

## 5. Incident playbooks

**5xx spike** → check Sentry for the top new issue; `kubectl -n neev logs deploy/neev-api | grep '"level": "ERROR"'`. If it started with a deploy, roll back first and investigate after.

**`/api/ready` failing (pods drained)** → `checks.database` false: check managed Postgres status, connection count (`DB_POOL_MAX` × workers × pods must stay under the DB's max connections; add PgBouncer if needed). `checks.cache` false: check Redis; the API keeps serving with degraded limits.

**Chat timeouts** → `neev_chat_requests_total{status="timeout"}` rising. Each worker runs one chat pipeline at a time, so queueing grows with traffic: scale out (HPA / `WEB_CONCURRENCY`), check CPU saturation, check that the Ollama/LLM endpoint (if enabled) is responding.

**Credential-stuffing / brute force** → `neev_rate_limited_total{rule="auth"}` and `login_failed` rows in `audit_events`. Lower `RATE_LIMIT_AUTH_PER_MIN`, block offending IPs at the edge (Cloudflare/WAF).

**Leaked JWT secret** → rotate `JWT_SECRET` in the secret manager and restart: every token becomes invalid and all users must log in again. Then review `audit_events` for suspicious logins.

**User data-deletion request (DPDP)** → user can self-serve via `DELETE /api/auth/me`; for requests by email, verify identity, then delete the user via an admin session and log the ticket id. Backups age out within the retention window.

## 6. Useful commands

```bash
# Smoke test a deployment
curl -fsS https://<domain>/api/health && curl -fsS https://<domain>/api/ready
# Trace one request
kubectl -n neev logs deploy/neev-api --since=1h | grep <request_id>
# Invalidate caches after a new cutoff data release (admin token)
curl -X POST -H "Authorization: Bearer $ADMIN_TOKEN" -H 'Content-Type: application/json' \
     -d '{"prefix": "v2.3:cutoff:"}' https://<domain>/api/admin/cache/invalidate
```

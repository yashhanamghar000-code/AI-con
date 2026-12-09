# Kubernetes deployment

Managed PostgreSQL (RDS / Cloud SQL / Neon) and managed Redis (ElastiCache / Memorystore /
Upstash) are expected; their URLs go in the `neev-secrets` Secret.

```bash
kubectl apply -f deploy/k8s/00-namespace-config.yaml
kubectl -n neev create secret generic neev-secrets --from-env-file=.env.production   # or External Secrets
kubectl apply -f deploy/k8s/10-api.yaml -f deploy/k8s/20-ingress.yaml
kubectl -n neev rollout status deploy/neev-api
```

* Rolling updates use `maxUnavailable: 0`, a `preStop` sleep and `terminationGracePeriodSeconds: 45`
  together with Gunicorn's `graceful_timeout` so in-flight chat requests drain.
* `/api/health` is liveness (process alive); `/api/ready` is readiness (DB + Redis reachable).
* Scale with the HPA; each pod runs `WEB_CONCURRENCY` Gunicorn workers.

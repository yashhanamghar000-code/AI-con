# -*- coding: utf-8 -*-
"""
Gunicorn configuration (production process manager).

Each worker is a separate process with its own copy of the cutoff index and
embedding model, so size ``WEB_CONCURRENCY`` to available memory
(~1–1.5 GB per worker). Scale further horizontally (more containers/pods).
"""
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
worker_class = "uvicorn.workers.UvicornWorker"
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))

# Long chat/discovery requests: keep below the load balancer's idle timeout.
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "120"))
graceful_timeout = int(os.environ.get("GUNICORN_GRACEFUL_TIMEOUT", "30"))  # drain on SIGTERM
keepalive = 75  # > typical LB idle timeout of 60s

# Recycle workers periodically to contain slow memory growth.
max_requests = int(os.environ.get("GUNICORN_MAX_REQUESTS", "2000"))
max_requests_jitter = 200

# Do NOT preload: DB pools and thread pools must be created per worker, after fork.
preload_app = False

forwarded_allow_ips = os.environ.get("FORWARDED_ALLOW_IPS", "*")
accesslog = None  # access logs come from the app's structured request middleware
errorlog = "-"
loglevel = os.environ.get("LOG_LEVEL", "info").lower()

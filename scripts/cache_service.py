"""
Admiro Production Cache Service.

Unified caching for cutoff queries, shortlist reports, sessions, rate-limit
counters and token revocation. Uses Redis when `REDIS_URL` is reachable (shared
across all workers/replicas); otherwise a thread-safe in-memory TTL cache
(per-process — fine for local dev, NOT for multi-worker production).

All keys are namespaced under ``KEY_PREFIX`` so invalidation never touches
data belonging to other applications on a shared Redis.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger("admiro.cache_service")

KEY_PREFIX = os.environ.get("CACHE_KEY_PREFIX", "admiro:")


class _MemoryCache:
    """Thread-safe in-memory cache with Time-To-Live (TTL) expiration."""

    def __init__(self, maxsize: int = 5000):
        self._maxsize = maxsize
        self._store: Dict[str, Tuple[float, Any]] = {}  # key -> (expires_at, value)
        self._lock = threading.Lock()

    def _evict_if_needed(self, key: str) -> None:
        if len(self._store) >= self._maxsize and key not in self._store:
            now = time.time()
            expired = [k for k, (exp, _) in self._store.items() if exp < now]
            for k in expired:
                self._store.pop(k, None)
            if len(self._store) >= self._maxsize:
                oldest = sorted(self._store.keys(), key=lambda k: self._store[k][0])[: max(1, self._maxsize // 10)]
                for k in oldest:
                    self._store.pop(k, None)

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                return None
            expires_at, val = entry
            if time.time() > expires_at:
                del self._store[key]
                return None
            return val

    def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        with self._lock:
            self._evict_if_needed(key)
            self._store[key] = (time.time() + ttl_seconds, value)

    def incr(self, key: str, ttl_seconds: int) -> int:
        with self._lock:
            entry = self._store.get(key)
            now = time.time()
            if not entry or now > entry[0]:
                self._evict_if_needed(key)
                self._store[key] = (now + ttl_seconds, 1)
                return 1
            expires_at, val = entry
            new_val = int(val) + 1
            self._store[key] = (expires_at, new_val)
            return new_val

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


class CacheService:
    """
    Centralized caching layer: Redis if available, else in-memory.
    Supports versioned namespaces, TTLs, atomic counters, invalidation, and stats.
    """

    CACHE_VERSION = "v2.3"

    def __init__(self, redis_url: Optional[str] = None):
        self.redis_url = redis_url or os.environ.get("REDIS_URL")
        self._redis_client: Optional[Any] = None
        self._memory_cache = _MemoryCache()
        self.backend = "memory"
        self._hits = 0
        self._misses = 0
        self._stats_lock = threading.Lock()
        self._init_redis()

    def _init_redis(self) -> None:
        if not self.redis_url:
            logger.info("CacheService: REDIS_URL not set; using in-memory cache (single-process only).")
            return
        try:
            import redis
            client = redis.Redis.from_url(
                self.redis_url,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
                decode_responses=True,
                health_check_interval=30,
            )
            client.ping()
            self._redis_client = client
            self.backend = "redis"
            logger.info("CacheService: connected to Redis.")
        except Exception as exc:
            self._redis_client = None
            self.backend = "memory"
            logger.warning("CacheService: Redis unavailable (%s); falling back to in-memory cache.", exc)

    @staticmethod
    def _k(key: str) -> str:
        return key if key.startswith(KEY_PREFIX) else f"{KEY_PREFIX}{key}"

    def _record(self, hit: bool) -> None:
        with self._stats_lock:
            if hit:
                self._hits += 1
            else:
                self._misses += 1

    def ping(self) -> bool:
        if self._redis_client is None:
            return True
        try:
            return bool(self._redis_client.ping())
        except Exception:
            return False

    def get(self, key: str) -> Optional[Any]:
        k = self._k(key)
        if self._redis_client:
            try:
                raw = self._redis_client.get(k)
                if raw is not None:
                    self._record(True)
                    return json.loads(raw)
            except Exception as exc:
                logger.debug("Redis get failed: %s", exc)
        val = self._memory_cache.get(k)
        self._record(val is not None)
        return val

    def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        k = self._k(key)
        if self._redis_client:
            try:
                self._redis_client.setex(k, int(ttl_seconds), json.dumps(value, ensure_ascii=False, default=str))
                return
            except Exception as exc:
                logger.debug("Redis set failed: %s", exc)
        self._memory_cache.set(k, value, ttl_seconds=ttl_seconds)

    def incr(self, key: str, ttl_seconds: int) -> int:
        """Atomically increment a counter, setting TTL on first creation."""
        k = self._k(key)
        if self._redis_client:
            try:
                # SET NX EX + INCR works on every Redis version (EXPIRE NX needs 7+).
                pipe = self._redis_client.pipeline()
                pipe.set(k, 0, ex=int(ttl_seconds), nx=True)
                pipe.incr(k)
                _, count = pipe.execute()
                return int(count)
            except Exception as exc:
                logger.debug("Redis incr failed: %s", exc)
        return self._memory_cache.incr(k, ttl_seconds)

    def delete(self, key: str) -> None:
        k = self._k(key)
        if self._redis_client:
            try:
                self._redis_client.delete(k)
            except Exception:
                pass
        self._memory_cache.delete(k)

    # Convenience domain helpers
    def cache_cutoff(self, code: str, branch: str, category: str, data: Any, ttl: int = 7200) -> None:
        key = f"{self.CACHE_VERSION}:cutoff:{code}:{branch.lower()}:{category.upper()}"
        self.set(key, data, ttl_seconds=ttl)

    def get_cached_cutoff(self, code: str, branch: str, category: str) -> Optional[Any]:
        key = f"{self.CACHE_VERSION}:cutoff:{code}:{branch.lower()}:{category.upper()}"
        return self.get(key)

    def cache_session(self, session_id: str, data: Any, ttl: int = 86400) -> None:
        self.set(f"session:{session_id}", data, ttl_seconds=ttl)

    def get_cached_session(self, session_id: str) -> Optional[Any]:
        return self.get(f"session:{session_id}")

    def get_stats(self) -> Dict[str, Any]:
        """Return cache observability metrics."""
        total = self._hits + self._misses
        return {
            "backend": self.backend,
            "cache_version": self.CACHE_VERSION,
            "memory_entries": len(self._memory_cache._store),
            "hits": self._hits,
            "misses": self._misses,
            "hit_ratio": round(self._hits / total, 4) if total else 0.0,
        }

    def invalidate_prefix(self, prefix: str) -> int:
        """Delete all keys under ``KEY_PREFIX + prefix``. Returns keys removed (approx. for Redis)."""
        full = self._k(prefix)
        removed = 0
        if self._redis_client:
            try:
                batch = []
                for key in self._redis_client.scan_iter(match=f"{full}*", count=500):
                    batch.append(key)
                    if len(batch) >= 500:
                        removed += self._redis_client.delete(*batch)
                        batch = []
                if batch:
                    removed += self._redis_client.delete(*batch)
            except Exception as exc:
                logger.warning("Redis prefix invalidation failed: %s", exc)
        with self._memory_cache._lock:
            for key in [k for k in self._memory_cache._store if k.startswith(full)]:
                self._memory_cache._store.pop(key, None)
                removed += 1
        return removed

    # Security state that "clear all cache" must never wipe (e.g. revoked tokens after logout).
    PROTECTED_PREFIXES = ("auth:",)

    def invalidate_all(self) -> None:
        """Clear this application's namespace only (never FLUSHDB on a shared Redis), keeping security state."""
        protected = tuple(self._k(p) for p in self.PROTECTED_PREFIXES)
        full = self._k("")
        if self._redis_client:
            try:
                batch = []
                for key in self._redis_client.scan_iter(match=f"{full}*", count=500):
                    name = key.decode() if isinstance(key, bytes) else key
                    if name.startswith(protected):
                        continue
                    batch.append(key)
                    if len(batch) >= 500:
                        self._redis_client.delete(*batch)
                        batch = []
                if batch:
                    self._redis_client.delete(*batch)
            except Exception as exc:
                logger.warning("Redis invalidation failed: %s", exc)
        with self._memory_cache._lock:
            for key in [k for k in self._memory_cache._store if not k.startswith(protected)]:
                self._memory_cache._store.pop(key, None)


_GLOBAL_CACHE: Optional[CacheService] = None
_CACHE_LOCK = threading.Lock()


def get_cache_service() -> CacheService:
    global _GLOBAL_CACHE
    with _CACHE_LOCK:
        if _GLOBAL_CACHE is None:
            _GLOBAL_CACHE = CacheService()
        return _GLOBAL_CACHE

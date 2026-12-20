# -*- coding: utf-8 -*-
"""
Dependency-free Prometheus metrics (text exposition format 0.0.4).

Exposed at ``GET /metrics``. Metrics are per-process; with multiple Gunicorn
workers scrape each pod/container (Kubernetes) or switch to
``prometheus_client`` multiprocess mode. Labels use the *route template*
(e.g. ``/api/colleges/{institute_code}``) to keep cardinality bounded.
"""

import threading
import time
from collections import defaultdict
from typing import Dict, Tuple

LATENCY_BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0)

_lock = threading.Lock()
_counters: Dict[Tuple[str, Tuple[Tuple[str, str], ...]], float] = defaultdict(float)
_hist_buckets: Dict[Tuple[str, Tuple[Tuple[str, str], ...]], list] = {}
_hist_sum: Dict[Tuple[str, Tuple[Tuple[str, str], ...]], float] = defaultdict(float)
_hist_count: Dict[Tuple[str, Tuple[Tuple[str, str], ...]], int] = defaultdict(int)
_gauges: Dict[Tuple[str, Tuple[Tuple[str, str], ...]], float] = {}
_HELP = {
    "admiro_http_requests_total": ("counter", "Total HTTP requests"),
    "admiro_http_request_duration_seconds": ("histogram", "HTTP request latency"),
    "admiro_rate_limited_total": ("counter", "Requests rejected by the rate limiter"),
    "admiro_chat_requests_total": ("counter", "Chat queries by outcome"),
    "admiro_chat_duration_seconds": ("histogram", "Chat pipeline latency"),
    "admiro_auth_events_total": ("counter", "Authentication events"),
    "admiro_cache_hit_ratio": ("gauge", "Cache hit ratio since process start"),
    "admiro_process_start_time_seconds": ("gauge", "Process start time (unix)"),
}
_START = time.time()


def _key(name: str, labels: Dict[str, str]):
    return name, tuple(sorted((k, str(v)) for k, v in labels.items()))


def inc(name: str, labels: Dict[str, str] = None, value: float = 1.0) -> None:
    with _lock:
        _counters[_key(name, labels or {})] += value


def observe(name: str, value: float, labels: Dict[str, str] = None) -> None:
    k = _key(name, labels or {})
    with _lock:
        buckets = _hist_buckets.setdefault(k, [0] * len(LATENCY_BUCKETS))
        for i, b in enumerate(LATENCY_BUCKETS):
            if value <= b:
                buckets[i] += 1
        _hist_sum[k] += value
        _hist_count[k] += 1


def set_gauge(name: str, value: float, labels: Dict[str, str] = None) -> None:
    with _lock:
        _gauges[_key(name, labels or {})] = value


def _fmt_labels(labels, extra=None) -> str:
    items = list(labels) + (list(extra) if extra else [])
    if not items:
        return ""
    esc = lambda v: str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\n")
    return "{" + ",".join(f'{k}="{esc(v)}"' for k, v in items) + "}"


def render() -> str:
    set_gauge("admiro_process_start_time_seconds", _START)
    lines = []
    seen = set()

    def header(name):
        if name not in seen:
            seen.add(name)
            mtype, help_text = _HELP.get(name, ("untyped", name))
            lines.append(f"# HELP {name} {help_text}")
            lines.append(f"# TYPE {name} {mtype}")

    with _lock:
        for (name, labels), v in sorted(_counters.items()):
            header(name)
            lines.append(f"{name}{_fmt_labels(labels)} {v}")
        for (name, labels), v in sorted(_gauges.items()):
            header(name)
            lines.append(f"{name}{_fmt_labels(labels)} {v}")
        for (name, labels), buckets in sorted(_hist_buckets.items()):
            header(name)
            for b, c in zip(LATENCY_BUCKETS, buckets):
                lines.append(f"{name}_bucket{_fmt_labels(labels, [('le', b)])} {c}")
            lines.append(f"{name}_bucket{_fmt_labels(labels, [('le', '+Inf')])} {_hist_count[(name, labels)]}")
            lines.append(f"{name}_sum{_fmt_labels(labels)} {_hist_sum[(name, labels)]}")
            lines.append(f"{name}_count{_fmt_labels(labels)} {_hist_count[(name, labels)]}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Latency tracker: recent samples per route for p50/p95 summaries + slow alerts
# ---------------------------------------------------------------------------
_RECENT_MAX = 500
_recent: Dict[str, list] = {}
_slow_counts: Dict[str, int] = defaultdict(int)
_slow_events: list = []  # newest last, bounded


def record_latency(name: str, seconds: float, slow_threshold: float = None, detail: Dict[str, str] = None) -> bool:
    """Keep the last ``_RECENT_MAX`` samples for ``name``. Returns True when the sample is slow."""
    slow = slow_threshold is not None and seconds >= slow_threshold
    with _lock:
        buf = _recent.setdefault(name, [])
        buf.append(seconds)
        if len(buf) > _RECENT_MAX:
            del buf[: len(buf) - _RECENT_MAX]
        if slow:
            _slow_counts[name] += 1
            _slow_events.append({"name": name, "ms": round(seconds * 1000), "at": round(time.time()),
                                 **(detail or {})})
            if len(_slow_events) > 50:
                del _slow_events[: len(_slow_events) - 50]
    return slow


def _pct(sorted_vals, q: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def latency_summary() -> Dict[str, object]:
    """p50 / p95 / max (ms) over the recent window for every tracked name, plus recent slow events."""
    with _lock:
        snap = {k: sorted(v) for k, v in _recent.items()}
        slow = dict(_slow_counts)
        events = list(_slow_events[-20:])
    routes = {
        k: {"samples": len(v), "p50_ms": round(_pct(v, 0.5) * 1000, 1), "p95_ms": round(_pct(v, 0.95) * 1000, 1),
            "max_ms": round(v[-1] * 1000, 1) if v else 0.0, "slow": slow.get(k, 0)}
        for k, v in snap.items()
    }
    return {"window": _RECENT_MAX, "routes": dict(sorted(routes.items(), key=lambda kv: -kv[1]["p95_ms"])),
            "recent_slow": list(reversed(events)), "uptime_seconds": round(time.time() - _START)}


def reset_latency() -> None:
    with _lock:
        _recent.clear()
        _slow_counts.clear()
        _slow_events.clear()


def counter_values(name: str) -> Dict[str, float]:
    """Current values of one counter in this process, keyed by its labels ("guard=crisis,action=blocked")."""
    with _lock:
        items = [(labels, v) for (n, labels), v in _counters.items() if n == name]
    return {",".join(f"{k}={val}" for k, val in labels): v for labels, v in items}

# -*- coding: utf-8 -*-
"""Read-only numbers for the admin panel: overview, chat quality and data status."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from admiro_backend.services.admin.admin_repository import AdminRepository, days_ago

ROOT = Path(__file__).resolve().parents[3]
CUTOFF_DIR = ROOT / "cutoffs" / "phase3_final_staging"
DATA_FILES = {
    "College details and FRA fees": ROOT / "data" / "maharashtra_colleges_master_metrics.json",
    "Fee schemes (TFWS, EBC, concessions)": ROOT / "admiro_backend" / "content" / "fee_schemes.json",
    "CAP rules and guidance": ROOT / "data" / "admission_guidance.json",
    "College name aliases": ROOT / "data" / "college_aliases.json",
}


def _mtime(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


class InsightsService:
    def __init__(self, db, chat_service=None):
        self.db = db
        self.repo = AdminRepository(db)
        self.chat_service = chat_service

    def overview(self, days: int = 14) -> Dict[str, Any]:
        from admiro_backend.config.settings import settings
        from admiro_backend.core import metrics
        counts = self.repo.overview_counts(days)
        latency = metrics.latency_summary()
        return {
            **counts,
            "days": days,
            "tool_usage": self.repo.tool_usage(days_ago(days)),
            "feedback": self.repo.feedback_counts(days_ago(days)),
            "latency": latency,
            "slow_threshold_ms": round(settings.SLOW_REQUEST_SECONDS * 1000),
            "system": {
                "version": settings.APP_VERSION,
                "environment": settings.ENVIRONMENT,
                "database": "postgresql" if self.db.is_postgres else "sqlite",
                "schema_version": self.db.schema_version(),
                "chat_engine_loaded": bool(self.chat_service is not None and self.chat_service._orchestrator is not None),
            },
        }

    def quality(self) -> Dict[str, Any]:
        from admiro_backend.core import metrics
        guards: Dict[str, float] = {}
        for labels, value in metrics.counter_values("admiro_guardrail_events_total").items():
            parts = dict(p.split("=", 1) for p in labels.split(",") if "=" in p)
            key = parts.get("guard", "other")
            guards[key] = guards.get(key, 0) + value
        return {
            "feedback_counts": self.repo.feedback_counts(days_ago(30)),
            "bad_answers": self.repo.list_feedback(rating=-1, limit=50),
            "unanswered": self.repo.unanswered(limit=40),
            "guardrail_hits_since_restart": guards,
            "test_set": self._eval_history(),
        }

    @staticmethod
    def _eval_history() -> List[Dict[str, Any]]:
        out = []
        for name in ("baseline", "latest"):
            path = ROOT / "eval" / "chat" / f"{name}.json"
            try:
                meta = json.loads(path.read_text(encoding="utf-8")).get("meta") or {}
            except (OSError, ValueError):
                continue
            total = int(meta.get("total") or 0)
            out.append({"name": name, "when": meta.get("when"), "passed": meta.get("passed"), "total": total,
                        "score": round(100 * int(meta.get("passed") or 0) / total, 1) if total else None})
        return out

    @staticmethod
    def data_status() -> Dict[str, Any]:
        years = []
        if CUTOFF_DIR.is_dir():
            for d in sorted(p for p in CUTOFF_DIR.iterdir() if p.is_dir()):
                files = [f for f in d.glob("*.json") if not f.name.startswith((".", "_"))
                         and f.name not in ("manifest.json", "schema.json")]
                if files:
                    newest = max(files, key=lambda f: f.stat().st_mtime)
                    years.append({"year": d.name, "colleges": len(files), "updated_at": _mtime(newest)})
        files = []
        for label, path in DATA_FILES.items():
            if path.exists():
                files.append({"name": label, "file": str(path.relative_to(ROOT)), "updated_at": _mtime(path),
                              "size_kb": round(os.path.getsize(path) / 1024, 1)})
            else:
                files.append({"name": label, "file": str(path.relative_to(ROOT)), "missing": True})
        try:
            from scripts.cache_service import get_cache_service
        except ImportError:  # pragma: no cover
            from cache_service import get_cache_service
        return {"cutoff_years": years, "files": files, "cache": get_cache_service().get_stats()}

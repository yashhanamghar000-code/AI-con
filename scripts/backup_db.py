#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Database backup with retention and restore verification.

  python scripts/backup_db.py                 # backup to ./backups, keep 14 days
  python scripts/backup_db.py --keep-days 30 --out /mnt/backups
  python scripts/backup_db.py --verify backups/admiro-sqlite-20261209T120000Z.db

* SQLite: uses the online backup API (consistent snapshot while the app runs),
  then runs ``PRAGMA integrity_check`` on the copy.
* PostgreSQL: ``pg_dump --format=custom`` (needs pg_dump on PATH). For managed
  Postgres, prefer the provider's automated snapshots + PITR and use this for
  extra off-site copies.
* Optional off-site upload: set ``BACKUP_S3_BUCKET`` (requires boto3 + AWS creds).

Schedule it (cron / Kubernetes CronJob) and run a restore drill monthly — see DEPLOYMENT.md.
"""

import argparse
import os
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def verify_sqlite(path: Path) -> bool:
    conn = sqlite3.connect(str(path))
    try:
        ok = conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        print(f"[verify] {path.name}: integrity={'ok' if ok else 'FAILED'} users={users}")
        return ok
    finally:
        conn.close()


def backup_sqlite(src: Path, out_dir: Path) -> Path:
    dest = out_dir / f"admiro-sqlite-{_stamp()}.db"
    src_conn = sqlite3.connect(str(src))
    dst_conn = sqlite3.connect(str(dest))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    if not verify_sqlite(dest):
        raise SystemExit(f"Backup verification failed: {dest}")
    return dest


def backup_postgres(url: str, out_dir: Path) -> Path:
    dest = out_dir / f"admiro-pg-{_stamp()}.dump"
    subprocess.run(["pg_dump", "--format=custom", "--no-owner", f"--file={dest}", url], check=True)
    subprocess.run(["pg_restore", "--list", str(dest)], check=True, stdout=subprocess.DEVNULL)
    print(f"[verify] {dest.name}: archive table of contents readable")
    return dest


def prune(out_dir: Path, keep_days: int) -> None:
    cutoff = time.time() - keep_days * 86400
    for f in out_dir.glob("admiro-*"):
        if f.stat().st_mtime < cutoff:
            f.unlink()
            print(f"[prune] removed {f.name}")


def upload_s3(path: Path) -> None:
    bucket = os.environ.get("BACKUP_S3_BUCKET")
    if not bucket:
        return
    import boto3  # optional dependency
    key = f"{os.environ.get('BACKUP_S3_PREFIX', 'admiro/db')}/{path.name}"
    boto3.client("s3").upload_file(str(path), bucket, key, ExtraArgs={"ServerSideEncryption": "AES256"})
    print(f"[upload] s3://{bucket}/{key}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "backups"))
    ap.add_argument("--keep-days", type=int, default=14)
    ap.add_argument("--verify", help="Only verify an existing SQLite backup file")
    args = ap.parse_args()

    if args.verify:
        raise SystemExit(0 if verify_sqlite(Path(args.verify)) else 1)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if url and url.startswith(("postgres://", "postgresql://")):
        dest = backup_postgres(url, out_dir)
    else:
        src = Path(os.environ.get("SQLITE_PATH") or ROOT / "ai_con_app.db")
        dest = backup_sqlite(src, out_dir)
    print(f"[backup] wrote {dest} ({dest.stat().st_size / 1024:.0f} KiB)")
    upload_s3(dest)
    prune(out_dir, args.keep_days)


if __name__ == "__main__":
    main()

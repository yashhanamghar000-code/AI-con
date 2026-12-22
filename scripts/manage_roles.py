#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Grant or revoke roles from the server side (requires database access, not an HTTP login).

  python scripts/manage_roles.py promote ops@example.in                # -> counselor
  python scripts/manage_roles.py promote parent@example.in --role parent
  python scripts/manage_roles.py demote ops@example.in                 # -> student
  python scripts/manage_roles.py list                                  # show non-student accounts

Student accounts can never become admins: the administrator logs in at /admin with ADMIN_EMAIL and
ADMIN_PASSWORD from the server environment (see docs/ADMIN.md). Roles are never derived from an email address,
because sign-up does not verify email ownership. Run it only AFTER the person has registered and
you have confirmed the account is theirs (e.g. they logged in and told you their user id).
Every change bumps the user's token version (forcing re-login) and is written to the audit log.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

from db import db_manager  # noqa: E402

ROLES = ("student", "parent", "counselor")  # no "admin": admins log in at /admin with ADMIN_EMAIL


def _set_role(identifier: str, role: str) -> int:
    user = db_manager.get_user_by_email(identifier) if "@" in identifier else db_manager.get_user_by_id(identifier)
    if not user:
        print(f"No account found for {identifier!r}. The person must register first.", file=sys.stderr)
        return 1
    db_manager.set_user_role(user["id"], role)
    db_manager.bump_token_version(user["id"])
    db_manager.record_audit_event("cli_role_change", user["id"], detail=f"{user.get('role') or 'student'}->{role}")
    print(f"{user['email']} ({user['id']}): role {user.get('role') or 'student'} -> {role}. "
          "They must log in again for it to take effect.")
    return 0


def _list() -> int:
    rows = db_manager._fetchall("SELECT id, email, role FROM users WHERE role IS NOT NULL AND role <> 'student'", ())
    for r in rows:
        print(f"{r['role']:<10} {r['id']:<20} {r['email']}")
    if not rows:
        print("No privileged accounts.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("promote", help="grant a role (default: counselor)")
    pr.add_argument("user", help="email or user id")
    pr.add_argument("--role", choices=ROLES, default="counselor")
    dm = sub.add_parser("demote", help="reset to student")
    dm.add_argument("user", help="email or user id")
    sub.add_parser("list", help="list non-student accounts")
    args = ap.parse_args()

    if args.cmd == "promote":
        return _set_role(args.user, args.role)
    if args.cmd == "demote":
        return _set_role(args.user, "student")
    return _list()


if __name__ == "__main__":
    sys.exit(main())

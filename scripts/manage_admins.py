#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Admin panel accounts from the server side (needs database access). Passwords are typed in, never put in code.

  python scripts/manage_admins.py create-super            # create or reset the super admin (asks for a password)
  python scripts/manage_admins.py hash                    # print a hash for ADMIN_SUPER_PASSWORD_HASH (deployments)
  python scripts/manage_admins.py list                    # show admin accounts
  python scripts/manage_admins.py unlock <username>       # clear a lockout after too many wrong passwords
  python scripts/manage_admins.py reset-2fa <username>    # lost phone: turn two-step login off so it can be set up again

The super admin's username is ADMIN_SUPER_USERNAME (default "admin.admiro").
Every change ends the account's open sessions and is written to the audit log.
"""

import argparse
import getpass
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

from admiro_backend.config.settings import settings  # noqa: E402
from admiro_backend.core.exceptions import ValidationError  # noqa: E402
from admiro_backend.services.admin.admin_auth import AdminAuthService  # noqa: E402
from admiro_backend.services.admin.admin_repository import AdminRepository  # noqa: E402
from admiro_backend.services.auth.hasher import Pbkdf2PasswordHasher  # noqa: E402
from db import db_manager  # noqa: E402


def _ask_password(username: str) -> str:
    checker = AdminAuthService(db_manager, Pbkdf2PasswordHasher(), token_provider=None)
    while True:
        first = getpass.getpass(f"New password for {username}: ")
        try:
            checker.validate_password(first, username)
        except ValidationError as e:
            print(f"  {e.message}")
            continue
        if getpass.getpass("Type it again: ") != first:
            print("  The two passwords did not match.")
            continue
        return first


def cmd_hash(_args) -> int:
    hashed = Pbkdf2PasswordHasher().hash_password(_ask_password(settings.ADMIN_SUPER_USERNAME))
    print("\nPut this in the server's environment (it is a one-way hash, not the password):")
    print(f"ADMIN_SUPER_PASSWORD_HASH={hashed}")
    return 0


def cmd_create_super(args) -> int:
    repo = AdminRepository(db_manager)
    username = (args.username or settings.ADMIN_SUPER_USERNAME).strip().lower()
    hashed = Pbkdf2PasswordHasher().hash_password(_ask_password(username))
    existing = repo.get_admin_by_username(username)
    if existing:
        repo.update_admin(existing["id"], bump_token_version=True, password_hash=hashed, role="super", status="active",
                          failed_attempts=0, locked_until=None,
                          **({"totp_enabled": 0, "totp_secret": None} if args.reset_2fa else {}))
        db_manager.record_audit_event("admin_super_reset", existing["id"], detail="manage_admins.py create-super")
        print(f"Updated super admin '{username}'." + (" Two-step login was reset." if args.reset_2fa else ""))
    else:
        admin_id = f"adm_{uuid.uuid4().hex[:12]}"
        repo.create_admin(admin_id, username, "Super admin", hashed, "super", created_by="manage_admins.py")
        db_manager.record_audit_event("admin_super_created", admin_id, detail=username)
        print(f"Created super admin '{username}'. Log in at /admin.")
    return 0


def cmd_list(_args) -> int:
    for a in AdminRepository(db_manager).list_admins():
        print(f"{a['username']:<24} {a['role']:<8} {a['status']:<9} 2FA={'on' if a['totp_enabled'] else 'off':<3} "
              f"last login {a['last_login_at'] or '-'}")
    return 0


def _find(username: str):
    repo = AdminRepository(db_manager)
    admin = repo.get_admin_by_username(username)
    if not admin:
        print(f"No admin account '{username}'.")
    return repo, admin


def cmd_unlock(args) -> int:
    repo, admin = _find(args.username)
    if not admin:
        return 1
    repo.update_admin(admin["id"], failed_attempts=0, locked_until=None)
    db_manager.record_audit_event("admin_unlocked", admin["id"], detail="manage_admins.py")
    print(f"Unlocked '{admin['username']}'.")
    return 0


def cmd_reset_2fa(args) -> int:
    repo, admin = _find(args.username)
    if not admin:
        return 1
    repo.update_admin(admin["id"], bump_token_version=True, totp_enabled=0, totp_secret=None)
    db_manager.record_audit_event("admin_2fa_reset", admin["id"], detail="manage_admins.py")
    print(f"Two-step login reset for '{admin['username']}'. They set it up again at the next login.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("hash").set_defaults(fn=cmd_hash)
    p = sub.add_parser("create-super")
    p.add_argument("--username", default=None)
    p.add_argument("--reset-2fa", action="store_true")
    p.set_defaults(fn=cmd_create_super)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    for name, fn in (("unlock", cmd_unlock), ("reset-2fa", cmd_reset_2fa)):
        p = sub.add_parser(name)
        p.add_argument("username")
        p.set_defaults(fn=fn)
    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

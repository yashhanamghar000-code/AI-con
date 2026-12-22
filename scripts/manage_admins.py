#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Admin panel login, from the server side (needs database access). Passwords are typed in, never put in code.

The ONLY administrator login is ADMIN_EMAIL + ADMIN_PASSWORD_HASH (or ADMIN_PASSWORD) in the server's
environment. To set or change the admin password, change the environment and restart the server.

  python scripts/manage_admins.py hash                    # type a password, get ADMIN_PASSWORD_HASH=... for the environment
  python scripts/manage_admins.py check                   # apply the environment now and show whether admin login is on
  python scripts/manage_admins.py list                    # show admin accounts
  python scripts/manage_admins.py unlock <email>          # clear a lockout after too many wrong passwords
  python scripts/manage_admins.py reset-2fa <email>       # lost phone: turn two-step login off so it can be set up again

Every change ends the account's open sessions and is written to the audit log.
"""

import argparse
import getpass
import sys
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
    hashed = Pbkdf2PasswordHasher().hash_password(_ask_password(settings.ADMIN_EMAIL))
    print("\nPut this in the server's environment (it is a one-way hash, not the password):")
    print(f"ADMIN_PASSWORD_HASH={hashed}")
    return 0


def cmd_check(_args) -> int:
    service = AdminAuthService(db_manager, Pbkdf2PasswordHasher(), token_provider=None)
    if not service.env_configured():
        print("Admin login is OFF. Set ADMIN_EMAIL and ADMIN_PASSWORD_HASH (or ADMIN_PASSWORD) and restart.")
        return 1
    row = service.ensure_super_admin()
    if row is None:
        print("Admin login is OFF: the password in the environment was refused (see the error above).")
        return 1
    print(f"Admin login is ON for {row['username']} (two-step login {'on' if row['totp_enabled'] else 'not set up yet'}).")
    return 0


def cmd_create_super(_args) -> int:
    print("The admin login now comes only from the server environment:\n"
          "  ADMIN_EMAIL=admin@yourdomain\n"
          "  ADMIN_PASSWORD_HASH=<output of: python scripts/manage_admins.py hash>\n"
          "Set them, restart the server, then run: python scripts/manage_admins.py check")
    return 1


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
    sub.add_parser("check").set_defaults(fn=cmd_check)
    sub.add_parser("create-super").set_defaults(fn=cmd_create_super)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    for name, fn in (("unlock", cmd_unlock), ("reset-2fa", cmd_reset_2fa)):
        p = sub.add_parser(name)
        p.add_argument("username")
        p.set_defaults(fn=fn)
    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

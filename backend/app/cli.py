"""python -m app.cli createuser|seed"""
from __future__ import annotations

import argparse
import getpass
import sys

from app.config import get_settings
from app.db import Database, run_migrations
from app.security import hash_password
from app.seed import seed_demo
from app.store import users as users_store


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    cu = sub.add_parser("createuser", help="create a user")
    cu.add_argument("--email", required=True)
    cu.add_argument("--name", required=True, help="display name")
    cu.add_argument("--role", choices=["user", "reviewer", "admin"], default="user")
    cu.add_argument("--password", help="omit to be prompted (preferred: avoids shell history)")
    sub.add_parser("seed", help="insert demo data (idempotent)")
    args = p.parse_args(argv)

    settings = get_settings()
    db = Database(settings.database_url)
    db.open()
    try:
        run_migrations(db)
        if args.cmd == "seed":
            print(seed_demo(db, settings))
            return 0
        password = args.password or getpass.getpass("Password: ")
        if len(password) < 8:
            print("error: password must be at least 8 characters", file=sys.stderr)
            return 2
        try:
            pw_hash = hash_password(password)
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        with db.connection() as conn:
            if users_store.get_by_email(conn, args.email):
                print("error: a user with that email already exists", file=sys.stderr)
                return 1
            user = users_store.create(conn, args.email, pw_hash, args.name, args.role)
        print(f"created user id={user['id']} email={user['email']} role={user['role']}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

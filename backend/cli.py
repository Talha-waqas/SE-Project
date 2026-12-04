"""Server CLI utilities: database initialization and safe initial admin bootstrap."""

from __future__ import annotations

import argparse
import getpass
import os
import sys

from backend.core.config import load_settings
from backend.core.security import ADMIN_ROLES, hash_secret_credential, validate_credential_strength
from backend.data.db import create_connection, init_schema, transaction
from backend.data.repositories import AdminRepository, AuditLogRepository
from backend.data.seed import seed_initial_data


def cmd_init_db() -> int:
    settings = load_settings()
    init_schema(settings.database_path)
    conn = create_connection(settings.database_path)
    try:
        seed_initial_data(conn)
    finally:
        conn.close()
    print(f"Database initialized and seeded at {settings.database_path}")
    return 0


def cmd_bootstrap_admin(args: argparse.Namespace) -> int:
    settings = load_settings()
    init_schema(settings.database_path)

    email = (args.email or os.environ.get("ADMIN_INITIAL_EMAIL") or "").strip().lower()
    if not email or "@" not in email:
        print("Error: Provide --email or set ADMIN_INITIAL_EMAIL.", file=sys.stderr)
        return 1

    full_name = (args.name or os.environ.get("ADMIN_INITIAL_NAME") or "Velocity Super Admin").strip()
    role = (args.role or "SUPER_ADMIN").strip().upper()
    if role not in ADMIN_ROLES:
        print(f"Error: Role must be one of {', '.join(ADMIN_ROLES)}.", file=sys.stderr)
        return 1

    prehashed = os.environ.get("ADMIN_INITIAL_PASSWORD_HASH", "").strip()
    if prehashed.startswith("$argon2id$"):
        pw_hash = prehashed
    else:
        raw_pw = os.environ.get("ADMIN_INITIAL_PASSWORD") or ""
        if not raw_pw:
            raw_pw = getpass.getpass(f"Enter password for {email} (min 12 chars): ")
            confirm_pw = getpass.getpass("Confirm password: ")
            if raw_pw != confirm_pw:
                print("Error: Passwords do not match.", file=sys.stderr)
                return 1
        errs = validate_credential_strength(raw_pw)
        if errs:
            print("Error: " + " ".join(errs), file=sys.stderr)
            return 1
        pw_hash = hash_secret_credential(raw_pw)

    conn = create_connection(settings.database_path)
    try:
        repo = AdminRepository()
        audit = AuditLogRepository()
        if repo.find_by_email(conn, email):
            print(f"Admin account '{email}' already exists. No changes made.")
            return 0
        with transaction(conn):
            created = repo.create_admin(
                conn, email=email, full_name=full_name, password_hash=pw_hash, role=role
            )
            audit.append(
                conn,
                actor_id=created["id"],
                actor_email=created["email"],
                actor_role=created["role"],
                action="admin.bootstrap",
                target_type="admin",
                target_id=str(created["id"]),
                summary=f"Bootstrapped initial {role} account via CLI",
                metadata={"role": role},
                ip_address="127.0.0.1",
                user_agent="velocity-cli",
            )
        print(f"Created {role} admin account: {created['email']}")
        return 0
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Velocity Backend CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Initialize SQLite schema and seed catalog")

    boot = sub.add_parser("bootstrap-admin", help="Provision an initial admin user")
    boot.add_argument("--email", help="Admin email (or ADMIN_INITIAL_EMAIL)")
    boot.add_argument("--name", help="Admin full name")
    boot.add_argument("--role", default="SUPER_ADMIN", help="RBAC role (default: SUPER_ADMIN)")

    parsed = parser.parse_args(argv)
    if parsed.command == "init-db":
        return cmd_init_db()
    if parsed.command == "bootstrap-admin":
        return cmd_bootstrap_admin(parsed)
    return 1


if __name__ == "__main__":
    sys.exit(main())

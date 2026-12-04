"""Pytest fixtures for isolated SQLite Flask application and RBAC test accounts."""

from __future__ import annotations

import secrets
from pathlib import Path

import pytest

from backend.app import create_app
from backend.core.security import hash_secret_credential
from backend.data.db import create_connection, transaction
from backend.data.repositories import AdminRepository


@pytest.fixture()
def app(tmp_path: Path):
    db_file = tmp_path / "test_velocity.db"
    ephemeral_secret = secrets.token_hex(32)
    flask_app = create_app(
        {
            "TESTING": True,
            "APP_ENV": "test",
            "DATABASE_PATH": str(db_file),
            "SESSION_SECRET": ephemeral_secret,
            "APP_ORIGIN": "http://localhost",
            "COOKIE_SECURE": "false",
        }
    )
    return flask_app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_accounts(app):
    """Provision isolated test admins across all four RBAC roles with runtime-generated credentials."""
    settings = app.config["VELOCITY_SETTINGS"]
    conn = create_connection(settings.database_path)
    repo = AdminRepository()
    accounts = {}
    try:
        with transaction(conn):
            for role in ("SUPER_ADMIN", "EDITOR", "OPERATOR", "VIEWER"):
                email = f"{role.lower()}@test.velocity.local"
                passphrase = "Test!" + secrets.token_urlsafe(12)
                created = repo.create_admin(
                    conn,
                    email=email,
                    full_name=f"Test {role}",
                    password_hash=hash_secret_credential(passphrase),
                    role=role,
                )
                accounts[role] = {"id": created["id"], "email": email, "passphrase": passphrase}
    finally:
        conn.close()
    return accounts


def login_as(client, email: str, passphrase: str) -> str:
    resp = client.post(
        "/api/v1/admin/auth/login",
        json={"email": email, "password": passphrase},
        headers={"Origin": "http://localhost"},
    )
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["csrfToken"]

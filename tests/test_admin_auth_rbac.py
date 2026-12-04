"""Security & authorization tests for /admin/login, sessions, CSRF, RBAC, and audit_logs."""

from __future__ import annotations

from tests.conftest import login_as


def test_unauthenticated_admin_routes_denied(client):
    for path in (
        "/api/v1/admin/auth/me",
        "/api/v1/admin/metrics",
        "/api/v1/admin/products",
        "/api/v1/admin/orders",
        "/api/v1/admin/audit-logs",
    ):
        res = client.get(path)
        assert res.status_code == 401
        assert "no-store" in res.headers.get("Cache-Control", "")


def test_login_uniform_error_and_rate_limit_lockout(client, admin_accounts):
    # Unknown email vs wrong password return identical uniform error
    r1 = client.post(
        "/api/v1/admin/auth/login",
        json={"email": "missing@velocity.local", "password": "wrong-password-123"},
        headers={"Origin": "http://localhost"},
    )
    r2 = client.post(
        "/api/v1/admin/auth/login",
        json={"email": admin_accounts["VIEWER"]["email"], "password": "wrong-password-123"},
        headers={"Origin": "http://localhost"},
    )
    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r1.get_json()["title"] == r2.get_json()["title"] == "Invalid email or password."

    # Trigger lockout after 5 failed attempts on VIEWER
    for _ in range(4):
        client.post(
            "/api/v1/admin/auth/login",
            json={"email": admin_accounts["VIEWER"]["email"], "password": "wrong-password-123"},
            headers={"Origin": "http://localhost"},
        )
    locked = client.post(
        "/api/v1/admin/auth/login",
        json={"email": admin_accounts["VIEWER"]["email"], "password": admin_accounts["VIEWER"]["passphrase"]},
        headers={"Origin": "http://localhost"},
    )
    assert locked.status_code == 429
    assert "Retry-After" in locked.headers


def test_csrf_enforcement_and_session_revocation_on_logout(client, admin_accounts):
    csrf = login_as(client, admin_accounts["EDITOR"]["email"], admin_accounts["EDITOR"]["passphrase"])

    # Mutation without CSRF token is rejected
    no_csrf = client.post(
        "/api/v1/admin/products",
        json={
            "name": "Apex Carbon",
            "slug": "apex-carbon",
            "category": "running",
            "categoryLabel": "Road Run",
            "priceCents": 22000,
            "stockCount": 10,
            "description": "Carbon plated road racer built for marathon distance.",
            "imageUrl": "assets/hero_sneaker.png",
        },
        headers={"Origin": "http://localhost"},
    )
    assert no_csrf.status_code == 403

    # With valid CSRF token succeeds
    created = client.post(
        "/api/v1/admin/products",
        json={
            "name": "Apex Carbon",
            "slug": "apex-carbon",
            "category": "running",
            "categoryLabel": "Road Run",
            "priceCents": 22000,
            "stockCount": 10,
            "description": "Carbon plated road racer built for marathon distance.",
            "imageUrl": "assets/hero_sneaker.png",
        },
        headers={"Origin": "http://localhost", "X-CSRF-Token": csrf},
    )
    assert created.status_code == 201

    # Logout revokes session server-side
    out = client.post(
        "/api/v1/admin/auth/logout",
        json={},
        headers={"Origin": "http://localhost", "X-CSRF-Token": csrf},
    )
    assert out.status_code == 200
    assert client.get("/api/v1/admin/auth/me").status_code == 401


def test_rbac_matrix_and_step_up_delete_and_audit_logs(client, admin_accounts):
    # VIEWER cannot create products or read audit logs
    viewer_csrf = login_as(client, admin_accounts["VIEWER"]["email"], admin_accounts["VIEWER"]["passphrase"])
    assert client.get("/api/v1/admin/metrics").status_code == 200
    assert client.get("/api/v1/admin/audit-logs").status_code == 403
    assert (
        client.post(
            "/api/v1/admin/products",
            json={"name": "Blocked", "slug": "blocked", "category": "running", "categoryLabel": "Run", "priceCents": 10000, "stockCount": 1, "description": "Should fail RBAC.", "imageUrl": "assets/hero_sneaker.png"},
            headers={"Origin": "http://localhost", "X-CSRF-Token": viewer_csrf},
        ).status_code
        == 403
    )

    # EDITOR can create/update products, cannot delete products or view audit logs
    editor_csrf = login_as(client, admin_accounts["EDITOR"]["email"], admin_accounts["EDITOR"]["passphrase"])
    prod = client.post(
        "/api/v1/admin/products",
        json={
            "name": "Temp Runner",
            "slug": "temp-runner",
            "category": "running",
            "categoryLabel": "Run",
            "priceCents": 15000,
            "stockCount": 5,
            "description": "Temporary test sneaker for RBAC validation.",
            "imageUrl": "assets/sneaker_1.png",
        },
        headers={"Origin": "http://localhost", "X-CSRF-Token": editor_csrf},
    )
    assert prod.status_code == 201
    prod_id = prod.get_json()["item"]["id"]

    assert (
        client.delete(
            f"/api/v1/admin/products/{prod_id}",
            json={"confirmPassword": admin_accounts["EDITOR"]["passphrase"]},
            headers={"Origin": "http://localhost", "X-CSRF-Token": editor_csrf},
        ).status_code
        == 403
    )

    # SUPER_ADMIN delete requires step-up password confirmation and writes audit_logs
    super_csrf = login_as(client, admin_accounts["SUPER_ADMIN"]["email"], admin_accounts["SUPER_ADMIN"]["passphrase"])
    bad_step_up = client.delete(
        f"/api/v1/admin/products/{prod_id}",
        json={"confirmPassword": "wrong-password"},
        headers={"Origin": "http://localhost", "X-CSRF-Token": super_csrf},
    )
    assert bad_step_up.status_code == 403

    ok_delete = client.delete(
        f"/api/v1/admin/products/{prod_id}",
        json={"confirmPassword": admin_accounts["SUPER_ADMIN"]["passphrase"]},
        headers={"Origin": "http://localhost", "X-CSRF-Token": super_csrf},
    )
    assert ok_delete.status_code == 200

    logs = client.get("/api/v1/admin/audit-logs")
    assert logs.status_code == 200
    actions = [entry["action"] for entry in logs.get_json()["items"]]
    assert "product.create" in actions
    assert "product.delete" in actions
    assert "auth.login.success" in actions

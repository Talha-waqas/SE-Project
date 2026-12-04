"""Security headers, fail-closed config, and negative input boundary tests."""

from __future__ import annotations

import pytest

from backend.core.config import ConfigurationError, load_settings


def test_fail_closed_missing_session_secret(tmp_path):
    with pytest.raises(ConfigurationError):
        load_settings(project_root=tmp_path, overrides={"TESTING": True, "SESSION_SECRET": "too-short"})


def test_vercel_env_defaults_to_tmp_db_and_vercel_origin(monkeypatch, tmp_path):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_URL", "se-project-demo.vercel.app")
    settings = load_settings(
        project_root=tmp_path,
        overrides={"SESSION_SECRET": "a" * 32},
    )
    assert settings.app_env == "production"
    assert settings.cookie_secure is True
    assert settings.database_path.name == "velocity.db"
    assert "tmp" in str(settings.database_path).lower()
    assert "https://se-project-demo.vercel.app" in settings.allowed_origins


def test_security_headers_and_csp_present(client):
    for route in ("/", "/admin/login", "/healthz"):
        res = client.get(route)
        assert res.status_code == 200
        assert res.headers.get("X-Content-Type-Options") == "nosniff"
        assert res.headers.get("X-Frame-Options") == "DENY"
        assert "script-src 'self'" in res.headers.get("Content-Security-Policy", "")
        assert "frame-ancestors 'none'" in res.headers.get("Content-Security-Policy", "")


def test_negative_boundaries_mass_assignment_and_malformed_json(client):
    malformed = client.post(
        "/api/v1/newsletter",
        data="{not-json",
        content_type="application/json",
        headers={"Origin": "http://localhost"},
    )
    assert malformed.status_code == 400

    wrong_ct = client.post("/api/v1/newsletter", data="email=a@b.com", headers={"Origin": "http://localhost"})
    assert wrong_ct.status_code == 400

    mass_assign = client.post(
        "/api/v1/newsletter",
        json={"email": "safe@example.com", "role": "SUPER_ADMIN"},
        headers={"Origin": "http://localhost"},
    )
    assert mass_assign.status_code == 422

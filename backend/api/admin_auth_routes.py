"""Hardened Admin authentication endpoints (/api/v1/admin/auth/*)."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, make_response

from backend.api.deps import (
    SESSION_COOKIE_NAME,
    enforce_same_origin,
    get_client_ip,
    get_db,
    get_settings,
    get_user_agent,
    parse_json_object,
    require_admin_roles,
)
from backend.core.security import ADMIN_ROLES
from backend.services.admin_auth_service import AdminAuthService

api = Blueprint("admin_auth_api", __name__)
_auth = AdminAuthService()


@api.post("/api/v1/admin/auth/login")
def admin_login():
    enforce_same_origin()
    settings = get_settings()
    payload = parse_json_object()
    email = str(payload.get("email") or "")
    candidate = str(payload.get("password") or "")

    result = _auth.login(
        get_db(),
        settings=settings,
        email=email,
        candidate_secret=candidate,
        ip_address=get_client_ip(),
        user_agent=get_user_agent(),
    )

    resp = make_response(
        jsonify({"admin": result["admin"], "csrfToken": result["csrfToken"]}),
        200,
    )
    resp.set_cookie(
        SESSION_COOKIE_NAME,
        result["sessionToken"],
        httponly=True,
        secure=settings.cookie_secure,
        samesite="Lax",
        path="/",
        max_age=settings.admin_session_absolute_ttl,
    )
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    return resp


@api.get("/api/v1/admin/auth/me")
@require_admin_roles(ADMIN_ROLES, require_csrf=False)
def admin_me():
    admin_ctx = g.admin_ctx
    csrf_token = _auth.issue_fresh_csrf(get_db(), admin_ctx["sessionId"])
    resp = make_response(
        jsonify(
            {
                "admin": {
                    "id": admin_ctx["id"],
                    "email": admin_ctx["email"],
                    "fullName": admin_ctx["fullName"],
                    "role": admin_ctx["role"],
                },
                "csrfToken": csrf_token,
            }
        ),
        200,
    )
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    return resp


@api.post("/api/v1/admin/auth/logout")
@require_admin_roles(ADMIN_ROLES, require_csrf=True)
def admin_logout():
    settings = get_settings()
    _auth.logout(
        get_db(),
        admin_ctx=g.admin_ctx,
        ip_address=get_client_ip(),
        user_agent=get_user_agent(),
    )
    resp = make_response(jsonify({"ok": True}), 200)
    resp.set_cookie(
        SESSION_COOKIE_NAME,
        "",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="Lax",
        path="/",
        max_age=0,
    )
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    resp.headers["Clear-Site-Data"] = '"cache", "cookies"'
    return resp


@api.post("/api/v1/admin/auth/change-password")
@require_admin_roles(ADMIN_ROLES, require_csrf=True)
def admin_change_password():
    settings = get_settings()
    payload = parse_json_object()
    _auth.change_credential(
        get_db(),
        admin_ctx=g.admin_ctx,
        current_secret=str(payload.get("currentPassword") or ""),
        new_secret=str(payload.get("newPassword") or ""),
        ip_address=get_client_ip(),
        user_agent=get_user_agent(),
    )
    resp = make_response(jsonify({"ok": True, "reauthRequired": True}), 200)
    resp.set_cookie(
        SESSION_COOKIE_NAME,
        "",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="Lax",
        path="/",
        max_age=0,
    )
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    return resp

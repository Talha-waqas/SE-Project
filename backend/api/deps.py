"""Shared Flask request helpers, session cookie extraction, CSRF, and RBAC guards."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from flask import current_app, g, request

from backend.core.config import Settings
from backend.core.errors import BadRequestError, ForbiddenError
from backend.core.security import is_same_origin_request
from backend.data.db import create_connection
from backend.services.admin_auth_service import AdminAuthService

SESSION_COOKIE_NAME = "velocity_admin_sid"
_AUTH_SERVICE = AdminAuthService()


def get_settings() -> Settings:
    return current_app.config["VELOCITY_SETTINGS"]


def get_db():
    if "db_conn" not in g:
        g.db_conn = create_connection(get_settings().database_path)
    return g.db_conn


def get_client_ip() -> str:
    # Only trust direct remote_addr unless behind an explicitly configured proxy
    return (request.remote_addr or "127.0.0.1")[:64]


def get_user_agent() -> str:
    return (request.headers.get("User-Agent") or "unknown")[:250]


def parse_json_object() -> dict[str, Any]:
    if not request.is_json:
        raise BadRequestError("Content-Type must be application/json.")
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise BadRequestError("Request body must be a valid JSON object.")
    return data


def enforce_same_origin() -> None:
    settings = get_settings()
    if not is_same_origin_request(
        request.headers.get("Origin"),
        request.headers.get("Referer"),
        request.host_url,
        settings.allowed_origins,
    ):
        raise ForbiddenError("Cross-origin state-changing request rejected.")


def require_admin_roles(allowed_roles: tuple[str, ...], *, require_csrf: bool = False) -> Callable:
    """Authenticate admin session cookie, enforce role membership, and verify CSRF on mutations."""

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any):
            settings = get_settings()
            raw_token = request.cookies.get(SESSION_COOKIE_NAME)
            conn = get_db()
            admin_ctx = _AUTH_SERVICE.authenticate_session(
                conn, settings=settings, raw_session_token=raw_token
            )
            if admin_ctx["role"] not in allowed_roles:
                raise ForbiddenError("Your role does not permit this action.")
            if require_csrf or request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                enforce_same_origin()
                _AUTH_SERVICE.verify_csrf(admin_ctx, request.headers.get("X-CSRF-Token"))
            g.admin_ctx = admin_ctx
            return fn(*args, **kwargs)

        return wrapper

    return decorator

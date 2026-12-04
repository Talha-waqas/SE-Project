"""Flask application factory, security headers middleware, and page routes."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from flask import Flask, g, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from backend.api.admin_auth_routes import api as admin_auth_bp
from backend.api.admin_routes import api as admin_bp
from backend.api.public_routes import api as public_bp
from backend.core.config import Settings, load_settings
from backend.core.errors import AppError, build_error_payload
from backend.core.logging import configure_logging
from backend.core.security import generate_opaque_token
from backend.data.db import create_connection, init_schema, transaction
from backend.data.repositories import AdminRepository
from backend.data.seed import seed_initial_data


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    project_root = Path(__file__).resolve().parents[1]
    settings: Settings = load_settings(project_root=project_root, overrides=test_config)

    app = Flask(
        __name__,
        template_folder=str(Path(__file__).resolve().parent / "templates"),
        static_folder=None,
    )
    admin_static_dir = Path(__file__).resolve().parent / "static"
    app.config["VELOCITY_SETTINGS"] = settings
    app.config["MAX_CONTENT_LENGTH"] = settings.max_content_length
    app.config["TESTING"] = settings.testing

    logger = configure_logging("WARNING" if settings.testing else "INFO")

    # Initialize SQLite schema & idempotent catalog seed
    init_schema(settings.database_path)
    seed_conn = create_connection(settings.database_path)
    try:
        seed_initial_data(seed_conn)
        boot_email = (os.environ.get("ADMIN_INITIAL_EMAIL") or "").strip().lower()
        boot_hash = (os.environ.get("ADMIN_INITIAL_PASSWORD_HASH") or "").strip()
        if boot_email and "@" in boot_email and boot_hash.startswith("$argon2id$"):
            admin_repo = AdminRepository()
            if not admin_repo.find_by_email(seed_conn, boot_email):
                with transaction(seed_conn):
                    admin_repo.create_admin(
                        seed_conn,
                        email=boot_email,
                        full_name="Velocity Super Admin",
                        password_hash=boot_hash,
                        role="SUPER_ADMIN",
                    )
    finally:
        seed_conn.close()

    # Register API Blueprints
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_auth_bp)
    app.register_blueprint(admin_bp)

    @app.before_request
    def _start_request() -> None:
        g.request_id = request.headers.get("X-Request-Id") or generate_opaque_token(12)
        g.request_start = time.perf_counter()

    @app.teardown_appcontext
    def _close_db(_exc: BaseException | None) -> None:
        conn = g.pop("db_conn", None)
        if conn is not None:
            conn.close()

    @app.after_request
    def _apply_security_headers(response):
        req_id = getattr(g, "request_id", "-")
        response.headers["X-Request-Id"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"

        csp = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "object-src 'none'; "
            "base-uri 'none'; "
            "frame-ancestors 'none'; "
            "form-action 'self'"
        )
        response.headers["Content-Security-Policy"] = csp

        if settings.app_env == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        if request.path.startswith("/admin") or request.path.startswith("/api/v1/admin"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
            response.headers["Pragma"] = "no-cache"

        # Structured access log (redacted)
        duration_ms = round((time.perf_counter() - getattr(g, "request_start", time.perf_counter())) * 1000, 2)
        logger.info(
            "http_request",
            extra={
                "extra_fields": {
                    "requestId": req_id,
                    "method": request.method,
                    "path": request.path,
                    "status": response.status_code,
                    "durationMs": duration_ms,
                }
            },
        )
        return response

    @app.errorhandler(AppError)
    def _handle_app_error(err: AppError):
        payload = build_error_payload(
            problem_type=err.problem_type,
            title=err.title,
            status=err.status_code,
            code=err.code,
            request_id=getattr(g, "request_id", "unknown"),
            errors=err.errors,
        )
        resp = jsonify(payload)
        resp.status_code = err.status_code
        for k, v in err.headers.items():
            resp.headers[k] = v
        return resp

    @app.errorhandler(RequestEntityTooLarge)
    def _handle_too_large(_err: RequestEntityTooLarge):
        payload = build_error_payload(
            problem_type="https://velocity.local/problems/payload-too-large",
            title="Request payload exceeds 1 MiB limit",
            status=413,
            code="payload_too_large",
            request_id=getattr(g, "request_id", "unknown"),
        )
        return jsonify(payload), 413

    @app.errorhandler(HTTPException)
    def _handle_http_error(err: HTTPException):
        if request.path.startswith("/api/"):
            payload = build_error_payload(
                problem_type="https://velocity.local/problems/http-error",
                title=err.name,
                status=err.code or 500,
                code=err.name.lower().replace(" ", "_"),
                request_id=getattr(g, "request_id", "unknown"),
            )
            return jsonify(payload), err.code or 500
        if err.code == 404:
            return render_template("404.html"), 404
        return err

    @app.errorhandler(Exception)
    def _handle_unexpected(err: Exception):
        logger.exception("unhandled_exception", extra={"extra_fields": {"requestId": getattr(g, "request_id", "-")}})
        if request.path.startswith("/api/"):
            payload = build_error_payload(
                problem_type="https://velocity.local/problems/internal-error",
                title="Something went wrong on our end",
                status=500,
                code="internal_error",
                request_id=getattr(g, "request_id", "unknown"),
            )
            return jsonify(payload), 500
        return render_template("404.html"), 500

    # --- Health & Crawler Routes ---
    @app.get("/healthz")
    def healthz():
        return jsonify({"status": "ok"}), 200

    @app.get("/readyz")
    def readyz():
        conn = create_connection(settings.database_path)
        try:
            conn.execute("SELECT 1").fetchone()
            return jsonify({"status": "ready"}), 200
        finally:
            conn.close()

    @app.get("/robots.txt")
    def robots_txt():
        return send_from_directory(str(project_root), "robots.txt", mimetype="text/plain")

    @app.get("/sitemap.xml")
    def sitemap_xml():
        return send_from_directory(str(project_root), "sitemap.xml", mimetype="application/xml")

    # --- Storefront Pages & Root Static Assets ---
    @app.get("/")
    @app.get("/index.html")
    def storefront_home():
        return send_from_directory(str(project_root), "index.html")

    @app.get("/product")
    @app.get("/product.html")
    def storefront_product():
        return send_from_directory(str(project_root), "product.html")

    @app.get("/checkout")
    @app.get("/checkout.html")
    def storefront_checkout():
        return send_from_directory(str(project_root), "checkout.html")

    @app.get("/styles.css")
    def storefront_css():
        return send_from_directory(str(project_root), "styles.css", mimetype="text/css")

    @app.get("/app.js")
    def storefront_js():
        return send_from_directory(str(project_root), "app.js", mimetype="application/javascript")

    @app.get("/assets/<path:filename>")
    def storefront_assets(filename: str):
        return send_from_directory(str(project_root / "assets"), filename)

    @app.get("/admin-assets/<path:filename>")
    def admin_assets(filename: str):
        return send_from_directory(str(admin_static_dir), filename)

    # --- Admin Dashboard Pages ---
    @app.get("/admin/login")
    def admin_login_page():
        return render_template("admin_login.html")

    @app.get("/admin")
    @app.get("/admin/")
    @app.get("/admin/<path:_subpath>")
    def admin_dashboard_page(_subpath: str = ""):
        return render_template("admin_dashboard.html")

    return app

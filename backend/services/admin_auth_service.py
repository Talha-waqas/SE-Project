"""Hardened admin authentication, session rotation, CSRF validation, and RBAC service."""

from __future__ import annotations

import sqlite3
import time
from typing import Any

from backend.core.config import Settings
from backend.core.errors import ForbiddenError, RateLimitError, UnauthorizedError, ValidationError
from backend.core.rate_limit import check_rate_limit
from backend.core.security import (
    ADMIN_ROLES,
    constant_time_equals,
    digest_opaque_token,
    dummy_credential_verify,
    generate_opaque_token,
    hash_secret_credential,
    needs_credential_rehash,
    validate_credential_strength,
    verify_secret_credential,
)
from backend.data.db import transaction
from backend.data.repositories import AdminRepository, AuditLogRepository

MAX_ACCOUNT_FAILURES = 5
ACCOUNT_LOCK_SECONDS = 900  # 15 minutes


class AdminAuthService:
    def __init__(self) -> None:
        self.admins = AdminRepository()
        self.audit = AuditLogRepository()

    def login(
        self,
        conn: sqlite3.Connection,
        *,
        settings: Settings,
        email: str,
        candidate_secret: str,
        ip_address: str,
        user_agent: str,
    ) -> dict[str, Any]:
        clean_email = (email or "").strip().lower()
        if not clean_email or not candidate_secret:
            raise ValidationError(
                "Enter your email and password.",
                errors={"email": ["Email is required."], "password": ["Password is required."]},
            )

        now_ts = int(time.time())

        # IP + Email sliding-window rate limit (5 attempts / 15 min)
        with transaction(conn):
            check_rate_limit(
                conn, bucket=f"admin_login_ip:{ip_address}", limit=15, window_seconds=900, now_ts=now_ts
            )
            check_rate_limit(
                conn,
                bucket=f"admin_login_acct:{clean_email}",
                limit=MAX_ACCOUNT_FAILURES,
                window_seconds=ACCOUNT_LOCK_SECONDS,
                now_ts=now_ts,
            )

        admin_row = self.admins.find_by_email(conn, clean_email)

        # Account-level lock check (still uniform or 429 on active lockout)
        if admin_row and admin_row["locked_until"] and int(admin_row["locked_until"]) > now_ts:
            retry_after = int(admin_row["locked_until"]) - now_ts
            with transaction(conn):
                self.audit.append(
                    conn,
                    actor_id=admin_row["id"],
                    actor_email=admin_row["email"],
                    actor_role=admin_row["role"],
                    action="auth.login.locked",
                    target_type="admin",
                    target_id=str(admin_row["id"]),
                    summary="Login blocked due to active account lockout",
                    metadata={"retryAfter": retry_after},
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
            raise RateLimitError(retry_after=retry_after)

        if not admin_row or not admin_row["is_active"]:
            dummy_credential_verify(candidate_secret)
            with transaction(conn):
                self.audit.append(
                    conn,
                    actor_id=admin_row["id"] if admin_row else None,
                    actor_email=clean_email,
                    actor_role=admin_row["role"] if admin_row else "UNKNOWN",
                    action="auth.login.failed",
                    target_type="admin",
                    target_id=str(admin_row["id"]) if admin_row else "unknown",
                    summary="Failed admin login attempt",
                    metadata={"reason": "invalid_credentials"},
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
            raise UnauthorizedError("Invalid email or password.")

        if not verify_secret_credential(admin_row["password_hash"], candidate_secret):
            failures = int(admin_row["failed_login_count"]) + 1
            locked_until = now_ts + ACCOUNT_LOCK_SECONDS if failures >= MAX_ACCOUNT_FAILURES else None
            with transaction(conn):
                self.admins.record_failed_login(conn, admin_row["id"], failures, locked_until)
                self.audit.append(
                    conn,
                    actor_id=admin_row["id"],
                    actor_email=admin_row["email"],
                    actor_role=admin_row["role"],
                    action="auth.login.failed",
                    target_type="admin",
                    target_id=str(admin_row["id"]),
                    summary="Failed admin login attempt",
                    metadata={"failedCount": failures, "locked": bool(locked_until)},
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
            if locked_until:
                raise RateLimitError(retry_after=ACCOUNT_LOCK_SECONDS)
            raise UnauthorizedError("Invalid email or password.")

        # Successful verification -> issue fresh session token (session rotation) & CSRF token
        raw_session_token = generate_opaque_token(32)
        raw_csrf_token = generate_opaque_token(24)
        token_hash = digest_opaque_token(raw_session_token)
        csrf_hash = digest_opaque_token(raw_csrf_token)
        expires_at = now_ts + settings.admin_session_absolute_ttl

        with transaction(conn):
            if needs_credential_rehash(admin_row["password_hash"]):
                self.admins.update_credential_hash(
                    conn, admin_row["id"], hash_secret_credential(candidate_secret)
                )
            self.admins.record_successful_login(conn, admin_row["id"])
            self.admins.create_session(
                conn,
                token_hash=token_hash,
                csrf_token_hash=csrf_hash,
                admin_id=admin_row["id"],
                ip_address=ip_address,
                user_agent=user_agent,
                expires_at=expires_at,
                last_active_at=now_ts,
            )
            self.audit.append(
                conn,
                actor_id=admin_row["id"],
                actor_email=admin_row["email"],
                actor_role=admin_row["role"],
                action="auth.login.success",
                target_type="admin",
                target_id=str(admin_row["id"]),
                summary=f"Admin {admin_row['email']} signed in",
                metadata={"role": admin_row["role"]},
                ip_address=ip_address,
                user_agent=user_agent,
            )

        return {
            "sessionToken": raw_session_token,
            "csrfToken": raw_csrf_token,
            "admin": {
                "id": admin_row["id"],
                "email": admin_row["email"],
                "fullName": admin_row["full_name"],
                "role": admin_row["role"],
            },
        }

    def authenticate_session(
        self, conn: sqlite3.Connection, *, settings: Settings, raw_session_token: str | None
    ) -> dict[str, Any]:
        if not raw_session_token:
            raise UnauthorizedError("Authentication required.")

        token_hash = digest_opaque_token(raw_session_token)
        row = self.admins.get_active_session(conn, token_hash)
        if not row or not row["is_active"]:
            raise UnauthorizedError("Session is invalid or expired.")

        now_ts = int(time.time())
        if int(row["expires_at"]) <= now_ts or (now_ts - int(row["last_active_at"])) > settings.admin_session_idle_ttl:
            with transaction(conn):
                self.admins.revoke_session(conn, row["session_id"], now_ts)
            raise UnauthorizedError("Session expired. Please sign in again.")

        with transaction(conn):
            self.admins.touch_session(conn, row["session_id"], now_ts)

        return {
            "sessionId": row["session_id"],
            "csrfTokenHash": row["csrf_token_hash"],
            "id": row["admin_id"],
            "email": row["email"],
            "fullName": row["full_name"],
            "role": row["role"],
        }

    def verify_csrf(self, admin_ctx: dict[str, Any], header_csrf_token: str | None) -> None:
        if not header_csrf_token:
            raise ForbiddenError("Missing CSRF token.")
        candidate_hash = digest_opaque_token(header_csrf_token.strip())
        if not constant_time_equals(admin_ctx["csrfTokenHash"], candidate_hash):
            raise ForbiddenError("Invalid CSRF token.")

    def issue_fresh_csrf(self, conn: sqlite3.Connection, session_id: int) -> str:
        raw_csrf = generate_opaque_token(24)
        csrf_hash = digest_opaque_token(raw_csrf)
        with transaction(conn):
            self.admins.update_session_csrf(conn, session_id, csrf_hash)
        return raw_csrf

    def verify_step_up(self, conn: sqlite3.Connection, admin_id: int, confirm_credential: str | None) -> None:
        if not confirm_credential:
            raise ForbiddenError("Password confirmation is required for this high-risk action.")
        row = self.admins.find_by_id(conn, admin_id)
        if not row or not verify_secret_credential(row["password_hash"], confirm_credential):
            raise ForbiddenError("Password confirmation failed.")

    def logout(
        self,
        conn: sqlite3.Connection,
        *,
        admin_ctx: dict[str, Any],
        ip_address: str,
        user_agent: str,
    ) -> None:
        now_ts = int(time.time())
        with transaction(conn):
            self.admins.revoke_session(conn, admin_ctx["sessionId"], now_ts)
            self.audit.append(
                conn,
                actor_id=admin_ctx["id"],
                actor_email=admin_ctx["email"],
                actor_role=admin_ctx["role"],
                action="auth.logout",
                target_type="admin",
                target_id=str(admin_ctx["id"]),
                summary=f"Admin {admin_ctx['email']} signed out",
                metadata={},
                ip_address=ip_address,
                user_agent=user_agent,
            )

    def change_credential(
        self,
        conn: sqlite3.Connection,
        *,
        admin_ctx: dict[str, Any],
        current_secret: str,
        new_secret: str,
        ip_address: str,
        user_agent: str,
    ) -> None:
        row = self.admins.find_by_id(conn, admin_ctx["id"])
        if not row or not verify_secret_credential(row["password_hash"], current_secret):
            raise ForbiddenError("Current password is incorrect.")
        strength_errors = validate_credential_strength(new_secret)
        if strength_errors:
            raise ValidationError("Password does not meet security requirements.", errors={"newPassword": strength_errors})

        new_hash = hash_secret_credential(new_secret)
        now_ts = int(time.time())
        with transaction(conn):
            self.admins.update_credential_hash(conn, admin_ctx["id"], new_hash)
            # Revoke other sessions on credential change
            self.admins.revoke_all_sessions_for_admin(conn, admin_ctx["id"], now_ts)
            self.audit.append(
                conn,
                actor_id=admin_ctx["id"],
                actor_email=admin_ctx["email"],
                actor_role=admin_ctx["role"],
                action="auth.password.change",
                target_type="admin",
                target_id=str(admin_ctx["id"]),
                summary=f"Admin {admin_ctx['email']} rotated password",
                metadata={},
                ip_address=ip_address,
                user_agent=user_agent,
            )

    def create_admin_account(
        self,
        conn: sqlite3.Connection,
        *,
        email: str,
        full_name: str,
        raw_secret: str,
        role: str,
        actor: dict[str, Any],
        ip_address: str,
        user_agent: str,
    ) -> dict[str, Any]:
        clean_email = (email or "").strip().lower()
        clean_name = (full_name or "").strip()
        clean_role = (role or "").strip().upper()
        errors: dict[str, list[str]] = {}
        if "@" not in clean_email or len(clean_email) > 254:
            errors["email"] = ["Enter a valid admin email address."]
        if len(clean_name) < 2 or len(clean_name) > 100:
            errors["fullName"] = ["Enter full name (2-100 characters)."]
        if clean_role not in ADMIN_ROLES:
            errors["role"] = [f"Role must be one of: {', '.join(ADMIN_ROLES)}."]
        pw_errs = validate_credential_strength(raw_secret or "")
        if pw_errs:
            errors["password"] = pw_errs
        if errors:
            raise ValidationError("Please review the admin account fields.", errors=errors)

        if self.admins.find_by_email(conn, clean_email):
            raise ValidationError("An admin with that email already exists.", errors={"email": ["Email already registered."]})

        hashed = hash_secret_credential(raw_secret)
        with transaction(conn):
            created = self.admins.create_admin(
                conn, email=clean_email, full_name=clean_name, password_hash=hashed, role=clean_role
            )
            self.audit.append(
                conn,
                actor_id=actor["id"],
                actor_email=actor["email"],
                actor_role=actor["role"],
                action="admin.create",
                target_type="admin",
                target_id=str(created["id"]),
                summary=f"Created {clean_role} account for {clean_email}",
                metadata={"role": clean_role},
                ip_address=ip_address,
                user_agent=user_agent,
            )
            return created

"""Pre-orders, newsletter subscriptions, and support inquiries."""

from __future__ import annotations

import re
import secrets
import sqlite3
from typing import Any

from backend.core.errors import ValidationError
from backend.core.security import has_crlf
from backend.data.db import transaction
from backend.data.repositories import EngagementRepository

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ALLOWED_SIZES = {"8", "8.5", "9", "9.5", "10", "10.5", "11", "12"}


class EngagementService:
    def __init__(self) -> None:
        self.repo = EngagementRepository()

    def create_preorder(self, conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
        allowed_keys = {"fullName", "email", "shoeSize", "productSlug", "company"}
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            raise ValidationError("Unexpected fields in pre-order request.")
        if str(payload.get("company") or "").strip():
            raise ValidationError("Unable to process request.")

        full_name = str(payload.get("fullName", "")).strip()
        email = str(payload.get("email", "")).strip().lower()
        shoe_size = str(payload.get("shoeSize", "9")).strip()
        product_slug = str(payload.get("productSlug", "velocity-v-max-fusion")).strip().lower()

        errors: dict[str, list[str]] = {}
        if len(full_name) < 2 or len(full_name) > 100 or has_crlf(full_name):
            errors["fullName"] = ["Enter your full name (2-100 characters)."]
        if not EMAIL_RE.match(email) or len(email) > 254 or has_crlf(email):
            errors["email"] = ["Enter an email like alex@example.com."]
        if shoe_size not in ALLOWED_SIZES:
            errors["shoeSize"] = ["Choose a valid US Men size (8 to 12)."]
        if errors:
            raise ValidationError("Please review the pre-order fields.", errors=errors)

        preorder_ref = "PRE-" + secrets.token_hex(3).upper()
        with transaction(conn):
            return self.repo.create_preorder(
                conn,
                preorder_ref=preorder_ref,
                full_name=full_name,
                email=email,
                shoe_size=shoe_size,
                product_slug=product_slug,
            )

    def subscribe_newsletter(self, conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
        allowed_keys = {"email", "company"}
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            raise ValidationError("Unexpected fields in subscription request.")
        if str(payload.get("company") or "").strip():
            raise ValidationError("Unable to process request.")

        email = str(payload.get("email", "")).strip().lower()
        if not EMAIL_RE.match(email) or len(email) > 254 or has_crlf(email):
            raise ValidationError(
                "Enter an email like alex@example.com.",
                errors={"email": ["Enter an email like alex@example.com."]},
            )
        with transaction(conn):
            return self.repo.upsert_subscriber(conn, email)

    def create_inquiry(self, conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
        allowed_keys = {"name", "email", "topic", "message", "company"}
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            raise ValidationError("Unexpected fields in contact request.")
        if str(payload.get("company") or "").strip():
            raise ValidationError("Unable to process request.")

        name = str(payload.get("name", "")).strip()
        email = str(payload.get("email", "")).strip().lower()
        topic = str(payload.get("topic", "General Support")).strip()
        message = str(payload.get("message", "")).strip()

        errors: dict[str, list[str]] = {}
        if len(name) < 2 or len(name) > 100 or has_crlf(name):
            errors["name"] = ["Enter your name (2-100 characters)."]
        if not EMAIL_RE.match(email) or len(email) > 254 or has_crlf(email):
            errors["email"] = ["Enter an email like alex@example.com."]
        if len(topic) < 2 or len(topic) > 80 or has_crlf(topic):
            errors["topic"] = ["Choose a valid topic."]
        if len(message) < 10 or len(message) > 2000:
            errors["message"] = ["Write at least 10 characters."]
        if errors:
            raise ValidationError("Please check the highlighted fields.", errors=errors)

        inquiry_ref = "INQ-" + secrets.token_hex(3).upper()
        with transaction(conn):
            return self.repo.create_inquiry(
                conn, inquiry_ref=inquiry_ref, name=name, email=email, topic=topic, message=message
            )

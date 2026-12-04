"""Order creation, server-side pricing, promo validation, and fulfillment services."""

from __future__ import annotations

import re
import secrets
import sqlite3
from typing import Any

from backend.core.errors import ConflictError, NotFoundError, ValidationError
from backend.core.security import has_crlf
from backend.data.db import transaction
from backend.data.repositories import AuditLogRepository, CatalogRepository, OrderRepository

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LAST4_RE = re.compile(r"^\d{4}$")
ALLOWED_ORDER_STATUSES = {"confirmed", "processing", "shipped", "delivered", "cancelled"}
TAX_RATE_BPS = 800  # 8.00%


class OrderService:
    def __init__(self) -> None:
        self.catalog = CatalogRepository()
        self.orders = OrderRepository()
        self.audit = AuditLogRepository()

    def validate_promo(self, conn: sqlite3.Connection, code: str, subtotal_cents: int) -> dict[str, Any]:
        clean_code = (code or "").strip().upper()
        if not clean_code or len(clean_code) > 32:
            raise ValidationError("Enter a valid promo code.", errors={"promoCode": ["Enter a valid promo code."]})
        row = self.orders.get_promo_code(conn, clean_code)
        if not row:
            raise ValidationError(
                "Invalid or expired promo code.",
                errors={"promoCode": ["Promo code not recognized."]},
            )
        pct = int(row["discount_percent"])
        discount_cents = round(subtotal_cents * (pct / 100.0)) if subtotal_cents > 0 else 0
        taxable = max(0, subtotal_cents - discount_cents)
        tax_cents = round(taxable * (TAX_RATE_BPS / 10_000.0))
        total_cents = taxable + tax_cents
        return {
            "code": row["code"],
            "discountPercent": pct,
            "discountCents": discount_cents,
            "taxCents": tax_cents,
            "totalCents": total_cents,
        }

    def create_order(
        self,
        conn: sqlite3.Connection,
        *,
        payload: dict[str, Any],
        idempotency_key: str | None,
    ) -> tuple[dict[str, Any], bool]:
        allowed_keys = {
            "customerName",
            "customerEmail",
            "customerPhone",
            "shippingAddress",
            "shippingCity",
            "shippingState",
            "shippingZip",
            "promoCode",
            "cardBrand",
            "cardLast4",
            "paymentToken",
            "items",
            "company",  # honeypot
        }
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            raise ValidationError(
                "Unexpected fields in checkout payload.",
                errors={k: ["Field is not permitted."] for k in sorted(unknown)},
            )

        # Honeypot silent bot trap -> treat as validation error without exposing logic
        if str(payload.get("company") or "").strip():
            raise ValidationError("Unable to process checkout submission.")

        # Idempotent replay check before mutating inventory
        clean_idem = (idempotency_key or "").strip()[:128] or None
        if clean_idem:
            existing = self.orders.get_by_idempotency_key(conn, clean_idem)
            if existing:
                return existing, True

        errors: dict[str, list[str]] = {}
        name = str(payload.get("customerName", "")).strip()
        email = str(payload.get("customerEmail", "")).strip().lower()
        phone = str(payload.get("customerPhone", "")).strip()
        address = str(payload.get("shippingAddress", "")).strip()
        city = str(payload.get("shippingCity", "")).strip()
        state = str(payload.get("shippingState", "")).strip()
        zip_code = str(payload.get("shippingZip", "")).strip()
        promo_raw = str(payload.get("promoCode") or "").strip().upper() or None
        card_brand = str(payload.get("cardBrand") or "DemoCard").strip()[:32]
        card_last4 = str(payload.get("cardLast4") or "").strip()
        payment_token = str(payload.get("paymentToken") or "").strip()

        if len(name) < 2 or len(name) > 120 or has_crlf(name):
            errors["customerName"] = ["Enter your full name (2-120 characters)."]
        if not EMAIL_RE.match(email) or len(email) > 254 or has_crlf(email):
            errors["customerEmail"] = ["Enter an email like alex@example.com."]
        if len(re.sub(r"[^\d+]", "", phone)) < 7 or len(phone) > 30:
            errors["customerPhone"] = ["Enter a valid phone number."]
        if len(address) < 4 or len(address) > 200:
            errors["shippingAddress"] = ["Enter your street address."]
        if len(city) < 2 or len(city) > 100:
            errors["shippingCity"] = ["Enter your city."]
        if len(state) < 2 or len(state) > 60:
            errors["shippingState"] = ["Enter your state or region."]
        if len(zip_code) < 3 or len(zip_code) > 20:
            errors["shippingZip"] = ["Enter your postal or ZIP code."]
        if not LAST4_RE.match(card_last4):
            errors["cardNumber"] = ["Enter a valid payment card number (13-19 digits)."]
        if not payment_token.startswith("tok_demo_") or len(payment_token) < 16 or len(payment_token) > 120:
            errors["paymentToken"] = ["Payment verification token is missing or invalid."]

        raw_items = payload.get("items")
        if not isinstance(raw_items, list) or not raw_items or len(raw_items) > 25:
            errors["items"] = ["Add at least one item to your bag before checking out."]

        if errors:
            raise ValidationError("Please check the highlighted checkout fields.", errors=errors)

        with transaction(conn):
            # Re-check idempotency inside transaction
            if clean_idem:
                existing = self.orders.get_by_idempotency_key(conn, clean_idem)
                if existing:
                    return existing, True

            resolved_items: list[dict[str, Any]] = []
            subtotal_cents = 0

            for idx, entry in enumerate(raw_items):
                if not isinstance(entry, dict):
                    raise ValidationError("Invalid cart item format.", errors={"items": ["Malformed cart item."]})
                ident = str(entry.get("slug") or entry.get("name") or "").strip()
                size = str(entry.get("size") or "US 9").strip()[:20]
                color = str(entry.get("color") or "Standard").strip()[:40]
                qty = entry.get("quantity", 1)
                if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1 or qty > 20:
                    raise ValidationError(
                        "Invalid item quantity.",
                        errors={"items": [f"Quantity for item #{idx + 1} must be 1 to 20."]},
                    )

                product = self.catalog.get_by_name_or_slug(conn, ident)
                if not product:
                    raise ValidationError(
                        "One or more items in your bag are no longer available.",
                        errors={"items": [f"Product '{ident}' was not found."]},
                    )

                # Atomic inventory decrement inside transaction
                if not self.catalog.decrement_stock(conn, product["id"], qty):
                    raise ConflictError(
                        f"Insufficient stock for {product['name']}. Only {product['stockCount']} left."
                    )

                unit_price_cents = int(product["priceCents"])
                subtotal_cents += unit_price_cents * qty
                resolved_items.append(
                    {
                        "product_id": product["id"],
                        "product_slug": product["slug"],
                        "product_name": product["name"],
                        "size": size,
                        "color": color,
                        "unit_price_cents": unit_price_cents,
                        "quantity": qty,
                    }
                )

            discount_cents = 0
            applied_promo: str | None = None
            if promo_raw:
                promo_row = self.orders.get_promo_code(conn, promo_raw)
                if not promo_row:
                    raise ValidationError(
                        "Promo code is invalid or expired.",
                        errors={"promoCode": ["Promo code not recognized."]},
                    )
                applied_promo = str(promo_row["code"])
                discount_cents = round(subtotal_cents * (int(promo_row["discount_percent"]) / 100.0))
                self.orders.increment_promo_usage(conn, applied_promo)

            taxable = max(0, subtotal_cents - discount_cents)
            tax_cents = round(taxable * (TAX_RATE_BPS / 10_000.0))
            total_cents = taxable + tax_cents

            order_ref = "VEL-" + secrets.token_hex(3).upper()
            created = self.orders.create_order(
                conn,
                order_ref=order_ref,
                idempotency_key=clean_idem,
                customer_name=name,
                customer_email=email,
                customer_phone=phone,
                shipping_address=address,
                shipping_city=city,
                shipping_state=state,
                shipping_zip=zip_code,
                promo_code=applied_promo,
                subtotal_cents=subtotal_cents,
                discount_cents=discount_cents,
                tax_cents=tax_cents,
                total_cents=total_cents,
                card_brand=card_brand,
                card_last4=card_last4,
                payment_token=payment_token,
                items=resolved_items,
            )
            return created, False

    def track_order(self, conn: sqlite3.Connection, *, order_ref: str, email: str) -> dict[str, Any]:
        clean_ref = (order_ref or "").strip().lstrip("#")
        clean_email = (email or "").strip().lower()
        if not clean_ref or not EMAIL_RE.match(clean_email):
            raise ValidationError(
                "Enter your order reference and email address.",
                errors={"orderRef": ["Enter an order reference like VEL-A1B2C3."]},
            )
        order = self.orders.get_by_ref_and_email(conn, clean_ref, clean_email)
        if not order:
            # Uniform message prevents order-ref enumeration
            raise NotFoundError("No matching order was found for that reference and email.")
        return {
            "orderRef": order["orderRef"],
            "status": order["status"],
            "totalFormatted": order["totalFormatted"],
            "createdAt": order["createdAt"],
            "items": [
                {"productName": i["productName"], "size": i["size"], "quantity": i["quantity"]}
                for i in order["items"]
            ],
        }

    def list_admin_orders(
        self,
        conn: sqlite3.Connection,
        *,
        status: str | None = None,
        search: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict[str, Any]:
        if status and status != "all" and status not in ALLOWED_ORDER_STATUSES:
            raise ValidationError("Invalid status filter.")
        limit = min(max(1, limit), 100)
        page = max(1, page)
        items, total = self.orders.list_orders(
            conn, status=status, search=search, limit=limit, offset=(page - 1) * limit
        )
        return {"items": items, "meta": {"page": page, "limit": limit, "total": total}}

    def update_order_status(
        self,
        conn: sqlite3.Connection,
        *,
        order_id: int,
        status: str,
        actor: dict[str, Any],
        ip_address: str,
        user_agent: str,
    ) -> dict[str, Any]:
        clean_status = (status or "").strip().lower()
        if clean_status not in ALLOWED_ORDER_STATUSES:
            raise ValidationError(
                "Invalid order status.",
                errors={"status": ["Choose confirmed, processing, shipped, delivered, or cancelled."]},
            )
        existing = self.orders.get_by_id(conn, order_id)
        if not existing:
            raise NotFoundError("Order not found.")
        with transaction(conn):
            updated = self.orders.update_status(conn, order_id, clean_status)
            assert updated is not None
            self.audit.append(
                conn,
                actor_id=actor["id"],
                actor_email=actor["email"],
                actor_role=actor["role"],
                action="order.status.update",
                target_type="order",
                target_id=str(order_id),
                summary=f"Updated order {existing['orderRef']} status from {existing['status']} to {clean_status}",
                metadata={"fromStatus": existing["status"], "toStatus": clean_status},
                ip_address=ip_address,
                user_agent=user_agent,
            )
            return updated

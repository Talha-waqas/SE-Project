"""Parameterized SQLite repositories for products, orders, engagement, admin auth, and audit logs."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from backend.data.db import utc_now_iso


def row_to_product_dto(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "category": row["category"],
        "categoryLabel": row["category_label"],
        "badge": row["badge"],
        "badgeVariant": row["badge_variant"],
        "priceCents": row["price_cents"],
        "priceFormatted": f"${row['price_cents'] / 100:.2f}",
        "stockCount": row["stock_count"],
        "weightGrams": row["weight_grams"],
        "description": row["description"],
        "specs": json.loads(row["specs_json"] or "{}"),
        "colors": json.loads(row["colors_json"] or "[]"),
        "sizes": json.loads(row["sizes_json"] or "[]"),
        "imageUrl": row["image_url"],
        "isFeatured": bool(row["is_featured"]),
        "isBestseller": bool(row["is_bestseller"]),
        "isActive": bool(row["is_active"]),
        "version": row["version"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def row_to_admin_dto(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "email": row["email"],
        "fullName": row["full_name"],
        "role": row["role"],
        "isActive": bool(row["is_active"]),
        "lastLoginAt": row["last_login_at"],
        "createdAt": row["created_at"],
    }


class CatalogRepository:
    def list_products(
        self,
        conn: sqlite3.Connection,
        *,
        include_inactive: bool = False,
        category: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        inc = 1 if include_inactive else 0
        cat = category.strip() if category and category != "all" else None
        like = f"%{search.strip()}%" if search and search.strip() else None
        rows = conn.execute(
            """
            SELECT * FROM products
             WHERE (? = 1 OR is_active = 1)
               AND (? IS NULL OR category = ?)
               AND (? IS NULL OR name LIKE ? OR category_label LIKE ? OR description LIKE ?)
             ORDER BY is_featured DESC, is_bestseller DESC, id ASC
             LIMIT ? OFFSET ?
            """,
            (inc, cat, cat, like, like, like, like, limit, offset),
        ).fetchall()
        return [row_to_product_dto(r) for r in rows]

    def count_products(
        self,
        conn: sqlite3.Connection,
        *,
        include_inactive: bool = False,
        category: str | None = None,
        search: str | None = None,
    ) -> int:
        inc = 1 if include_inactive else 0
        cat = category.strip() if category and category != "all" else None
        like = f"%{search.strip()}%" if search and search.strip() else None
        row = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM products
             WHERE (? = 1 OR is_active = 1)
               AND (? IS NULL OR category = ?)
               AND (? IS NULL OR name LIKE ? OR category_label LIKE ? OR description LIKE ?)
            """,
            (inc, cat, cat, like, like, like, like),
        ).fetchone()
        return int(row["cnt"]) if row else 0

    def get_by_slug(
        self, conn: sqlite3.Connection, slug: str, *, include_inactive: bool = False
    ) -> dict[str, Any] | None:
        if include_inactive:
            row = conn.execute("SELECT * FROM products WHERE slug = ?", (slug,)).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM products WHERE slug = ? AND is_active = 1", (slug,)
            ).fetchone()
        return row_to_product_dto(row) if row else None

    def get_by_id(self, conn: sqlite3.Connection, product_id: int) -> dict[str, Any] | None:
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return row_to_product_dto(row) if row else None

    def get_by_name_or_slug(self, conn: sqlite3.Connection, identifier: str) -> dict[str, Any] | None:
        row = conn.execute(
            "SELECT * FROM products WHERE (slug = ? OR LOWER(name) = LOWER(?)) AND is_active = 1",
            (identifier, identifier),
        ).fetchone()
        return row_to_product_dto(row) if row else None

    def decrement_stock(self, conn: sqlite3.Connection, product_id: int, qty: int) -> bool:
        now = utc_now_iso()
        cur = conn.execute(
            """
            UPDATE products
               SET stock_count = stock_count - ?, updated_at = ?
             WHERE id = ? AND is_active = 1 AND stock_count >= ?
            """,
            (qty, now, product_id, qty),
        )
        return cur.rowcount == 1

    def create_product(self, conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO products (
                slug, name, category, category_label, badge, badge_variant,
                price_cents, stock_count, weight_grams, description,
                specs_json, colors_json, sizes_json, image_url,
                is_featured, is_bestseller, is_active, version, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                data["slug"],
                data["name"],
                data["category"],
                data["category_label"],
                data["badge"],
                data["badge_variant"],
                data["price_cents"],
                data["stock_count"],
                data["weight_grams"],
                data["description"],
                json.dumps(data["specs"]),
                json.dumps(data["colors"]),
                json.dumps(data["sizes"]),
                data["image_url"],
                1 if data.get("is_featured") else 0,
                1 if data.get("is_bestseller") else 0,
                1 if data.get("is_active", True) else 0,
                now,
                now,
            ),
        )
        created = self.get_by_id(conn, int(cur.lastrowid))
        assert created is not None
        return created

    def update_product(
        self, conn: sqlite3.Connection, product_id: int, fields: dict[str, Any], expected_version: int | None
    ) -> dict[str, Any] | None:
        now = utc_now_iso()
        allowed_map = {
            "name": "name",
            "category": "category",
            "category_label": "category_label",
            "badge": "badge",
            "badge_variant": "badge_variant",
            "price_cents": "price_cents",
            "stock_count": "stock_count",
            "weight_grams": "weight_grams",
            "description": "description",
            "image_url": "image_url",
            "is_featured": "is_featured",
            "is_bestseller": "is_bestseller",
            "is_active": "is_active",
        }
        assignments: list[str] = ["version = version + 1", "updated_at = ?"]
        params: list[Any] = [now]
        for key, col in allowed_map.items():
            if key in fields:
                assignments.append(f"{col} = ?")
                val = fields[key]
                if key in {"is_featured", "is_bestseller", "is_active"}:
                    val = 1 if val else 0
                params.append(val)

        if "sizes" in fields:
            assignments.append("sizes_json = ?")
            params.append(json.dumps(fields["sizes"]))

        sql = "UPDATE products SET " + ", ".join(assignments) + " WHERE id = ?"
        params.append(product_id)
        if expected_version is not None:
            sql += " AND version = ?"
            params.append(expected_version)

        cur = conn.execute(sql, tuple(params))
        if cur.rowcount == 0:
            return None
        return self.get_by_id(conn, product_id)

    def delete_product(self, conn: sqlite3.Connection, product_id: int) -> bool:
        # Soft-deactivate if referenced by historical orders, hard delete otherwise
        ref = conn.execute(
            "SELECT 1 FROM order_items WHERE product_id = ? LIMIT 1", (product_id,)
        ).fetchone()
        if ref:
            cur = conn.execute(
                "UPDATE products SET is_active = 0, updated_at = ? WHERE id = ?",
                (utc_now_iso(), product_id),
            )
            return cur.rowcount == 1
        cur = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return cur.rowcount == 1


class OrderRepository:
    def get_promo_code(self, conn: sqlite3.Connection, code: str) -> sqlite3.Row | None:
        return conn.execute(
            "SELECT * FROM promo_codes WHERE UPPER(code) = UPPER(?) AND is_active = 1",
            (code.strip(),),
        ).fetchone()

    def increment_promo_usage(self, conn: sqlite3.Connection, code: str) -> None:
        conn.execute(
            "UPDATE promo_codes SET usage_count = usage_count + 1 WHERE UPPER(code) = UPPER(?)",
            (code,),
        )

    def get_by_idempotency_key(self, conn: sqlite3.Connection, key: str) -> dict[str, Any] | None:
        row = conn.execute("SELECT * FROM orders WHERE idempotency_key = ?", (key,)).fetchone()
        return self._hydrate_order(conn, row) if row else None

    def get_by_ref_and_email(
        self, conn: sqlite3.Connection, order_ref: str, email: str
    ) -> dict[str, Any] | None:
        row = conn.execute(
            "SELECT * FROM orders WHERE UPPER(order_ref) = UPPER(?) AND LOWER(customer_email) = LOWER(?)",
            (order_ref.strip(), email.strip()),
        ).fetchone()
        return self._hydrate_order(conn, row) if row else None

    def get_by_id(self, conn: sqlite3.Connection, order_id: int) -> dict[str, Any] | None:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return self._hydrate_order(conn, row) if row else None

    def list_orders(
        self,
        conn: sqlite3.Connection,
        *,
        status: str | None = None,
        search: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        st = status.strip() if status and status != "all" else None
        like = f"%{search.strip()}%" if search and search.strip() else None
        cnt_row = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM orders
             WHERE (? IS NULL OR status = ?)
               AND (? IS NULL OR order_ref LIKE ? OR customer_name LIKE ? OR customer_email LIKE ?)
            """,
            (st, st, like, like, like, like),
        ).fetchone()
        total = int(cnt_row["cnt"]) if cnt_row else 0
        rows = conn.execute(
            """
            SELECT * FROM orders
             WHERE (? IS NULL OR status = ?)
               AND (? IS NULL OR order_ref LIKE ? OR customer_name LIKE ? OR customer_email LIKE ?)
             ORDER BY id DESC LIMIT ? OFFSET ?
            """,
            (st, st, like, like, like, like, limit, offset),
        ).fetchall()
        return [self._hydrate_order(conn, r) for r in rows], total

    def create_order(
        self,
        conn: sqlite3.Connection,
        *,
        order_ref: str,
        idempotency_key: str | None,
        customer_name: str,
        customer_email: str,
        customer_phone: str,
        shipping_address: str,
        shipping_city: str,
        shipping_state: str,
        shipping_zip: str,
        promo_code: str | None,
        subtotal_cents: int,
        discount_cents: int,
        tax_cents: int,
        total_cents: int,
        card_brand: str,
        card_last4: str,
        payment_token: str,
        items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO orders (
                order_ref, idempotency_key, customer_name, customer_email, customer_phone,
                shipping_address, shipping_city, shipping_state, shipping_zip, promo_code,
                subtotal_cents, discount_cents, tax_cents, total_cents,
                card_brand, card_last4, payment_token, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'confirmed', ?, ?)
            """,
            (
                order_ref,
                idempotency_key,
                customer_name,
                customer_email,
                customer_phone,
                shipping_address,
                shipping_city,
                shipping_state,
                shipping_zip,
                promo_code,
                subtotal_cents,
                discount_cents,
                tax_cents,
                total_cents,
                card_brand,
                card_last4,
                payment_token,
                now,
                now,
            ),
        )
        order_id = int(cur.lastrowid)
        for item in items:
            conn.execute(
                """
                INSERT INTO order_items (
                    order_id, product_id, product_slug, product_name, size, color, unit_price_cents, quantity
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    item["product_id"],
                    item["product_slug"],
                    item["product_name"],
                    item["size"],
                    item["color"],
                    item["unit_price_cents"],
                    item["quantity"],
                ),
            )
        created = self.get_by_id(conn, order_id)
        assert created is not None
        return created

    def update_status(self, conn: sqlite3.Connection, order_id: int, status: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        cur = conn.execute(
            "UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
            (status, now, order_id),
        )
        if cur.rowcount == 0:
            return None
        return self.get_by_id(conn, order_id)

    def _hydrate_order(self, conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
        item_rows = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY id ASC", (row["id"],)
        ).fetchall()
        return {
            "id": row["id"],
            "orderRef": row["order_ref"],
            "customerName": row["customer_name"],
            "customerEmail": row["customer_email"],
            "customerPhone": row["customer_phone"],
            "shippingAddress": row["shipping_address"],
            "shippingCity": row["shipping_city"],
            "shippingState": row["shipping_state"],
            "shippingZip": row["shipping_zip"],
            "promoCode": row["promo_code"],
            "subtotalCents": row["subtotal_cents"],
            "discountCents": row["discount_cents"],
            "taxCents": row["tax_cents"],
            "totalCents": row["total_cents"],
            "totalFormatted": f"${row['total_cents'] / 100:.2f}",
            "cardBrand": row["card_brand"],
            "cardLast4": row["card_last4"],
            "status": row["status"],
            "createdAt": row["created_at"],
            "updatedAt": row["updated_at"],
            "items": [
                {
                    "productId": ir["product_id"],
                    "productSlug": ir["product_slug"],
                    "productName": ir["product_name"],
                    "size": ir["size"],
                    "color": ir["color"],
                    "unitPriceCents": ir["unit_price_cents"],
                    "quantity": ir["quantity"],
                }
                for ir in item_rows
            ],
        }


class EngagementRepository:
    def create_preorder(
        self, conn: sqlite3.Connection, *, preorder_ref: str, full_name: str, email: str, shoe_size: str, product_slug: str
    ) -> dict[str, Any]:
        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO preorders (preorder_ref, full_name, email, shoe_size, product_slug, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'reserved', ?)
            """,
            (preorder_ref, full_name, email, shoe_size, product_slug, now),
        )
        return {
            "id": int(cur.lastrowid),
            "preorderRef": preorder_ref,
            "fullName": full_name,
            "email": email,
            "shoeSize": shoe_size,
            "productSlug": product_slug,
            "status": "reserved",
            "createdAt": now,
        }

    def list_preorders(self, conn: sqlite3.Connection, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        rows = conn.execute(
            "SELECT * FROM preorders ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
        ).fetchall()
        return [
            {
                "id": r["id"],
                "preorderRef": r["preorder_ref"],
                "fullName": r["full_name"],
                "email": r["email"],
                "shoeSize": r["shoe_size"],
                "productSlug": r["product_slug"],
                "status": r["status"],
                "createdAt": r["created_at"],
            }
            for r in rows
        ]

    def upsert_subscriber(self, conn: sqlite3.Connection, email: str) -> dict[str, Any]:
        now = utc_now_iso()
        existing = conn.execute(
            "SELECT * FROM newsletter_subscribers WHERE LOWER(email) = LOWER(?)", (email,)
        ).fetchone()
        if existing:
            if existing["status"] != "active":
                conn.execute(
                    "UPDATE newsletter_subscribers SET status = 'active' WHERE id = ?",
                    (existing["id"],),
                )
            return {
                "id": existing["id"],
                "email": existing["email"],
                "status": "active",
                "createdAt": existing["created_at"],
            }
        cur = conn.execute(
            "INSERT INTO newsletter_subscribers (email, status, created_at) VALUES (?, 'active', ?)",
            (email.lower(), now),
        )
        return {"id": int(cur.lastrowid), "email": email.lower(), "status": "active", "createdAt": now}

    def list_subscribers(self, conn: sqlite3.Connection, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        rows = conn.execute(
            "SELECT * FROM newsletter_subscribers ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
        ).fetchall()
        return [
            {"id": r["id"], "email": r["email"], "status": r["status"], "createdAt": r["created_at"]}
            for r in rows
        ]

    def create_inquiry(
        self, conn: sqlite3.Connection, *, inquiry_ref: str, name: str, email: str, topic: str, message: str
    ) -> dict[str, Any]:
        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO contact_inquiries (inquiry_ref, name, email, topic, message, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'open', ?)
            """,
            (inquiry_ref, name, email, topic, message, now),
        )
        return {
            "id": int(cur.lastrowid),
            "inquiryRef": inquiry_ref,
            "name": name,
            "email": email,
            "topic": topic,
            "message": message,
            "status": "open",
            "createdAt": now,
        }

    def list_inquiries(self, conn: sqlite3.Connection, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        rows = conn.execute(
            "SELECT * FROM contact_inquiries ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
        ).fetchall()
        return [
            {
                "id": r["id"],
                "inquiryRef": r["inquiry_ref"],
                "name": r["name"],
                "email": r["email"],
                "topic": r["topic"],
                "message": r["message"],
                "status": r["status"],
                "createdAt": r["created_at"],
            }
            for r in rows
        ]


class AdminRepository:
    def find_by_email(self, conn: sqlite3.Connection, email: str) -> sqlite3.Row | None:
        return conn.execute(
            "SELECT * FROM admins WHERE LOWER(email) = LOWER(?)", (email.strip(),)
        ).fetchone()

    def find_by_id(self, conn: sqlite3.Connection, admin_id: int) -> sqlite3.Row | None:
        return conn.execute("SELECT * FROM admins WHERE id = ?", (admin_id,)).fetchone()

    def list_admins(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute("SELECT * FROM admins ORDER BY id ASC").fetchall()
        return [row_to_admin_dto(r) for r in rows]

    def create_admin(
        self,
        conn: sqlite3.Connection,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        role: str,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO admins (email, full_name, password_hash, role, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, 1, ?, ?)
            """,
            (email.strip().lower(), full_name.strip(), password_hash, role, now, now),
        )
        row = self.find_by_id(conn, int(cur.lastrowid))
        assert row is not None
        return row_to_admin_dto(row)

    def record_failed_login(
        self, conn: sqlite3.Connection, admin_id: int, failed_count: int, locked_until: int | None
    ) -> None:
        conn.execute(
            "UPDATE admins SET failed_login_count = ?, locked_until = ?, updated_at = ? WHERE id = ?",
            (failed_count, locked_until, utc_now_iso(), admin_id),
        )

    def record_successful_login(self, conn: sqlite3.Connection, admin_id: int) -> None:
        now = utc_now_iso()
        conn.execute(
            """
            UPDATE admins
               SET failed_login_count = 0, locked_until = NULL, last_login_at = ?, updated_at = ?
             WHERE id = ?
            """,
            (now, now, admin_id),
        )

    def update_credential_hash(self, conn: sqlite3.Connection, admin_id: int, new_hash: str) -> None:
        conn.execute(
            "UPDATE admins SET password_hash = ?, updated_at = ? WHERE id = ?",
            (new_hash, utc_now_iso(), admin_id),
        )

    def create_session(
        self,
        conn: sqlite3.Connection,
        *,
        token_hash: str,
        csrf_token_hash: str,
        admin_id: int,
        ip_address: str,
        user_agent: str,
        expires_at: int,
        last_active_at: int,
    ) -> int:
        cur = conn.execute(
            """
            INSERT INTO admin_sessions (
                token_hash, csrf_token_hash, admin_id, ip_address, user_agent,
                expires_at, last_active_at, revoked_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?)
            """,
            (
                token_hash,
                csrf_token_hash,
                admin_id,
                ip_address[:64],
                user_agent[:250],
                expires_at,
                last_active_at,
                utc_now_iso(),
            ),
        )
        return int(cur.lastrowid)

    def get_active_session(self, conn: sqlite3.Connection, token_hash: str) -> sqlite3.Row | None:
        return conn.execute(
            """
            SELECT s.id AS session_id, s.token_hash, s.csrf_token_hash, s.admin_id,
                   s.expires_at, s.last_active_at, s.revoked_at,
                   a.email, a.full_name, a.role, a.is_active, a.password_hash
              FROM admin_sessions s
              JOIN admins a ON a.id = s.admin_id
             WHERE s.token_hash = ? AND s.revoked_at IS NULL
            """,
            (token_hash,),
        ).fetchone()

    def touch_session(self, conn: sqlite3.Connection, session_id: int, now_ts: int) -> None:
        conn.execute(
            "UPDATE admin_sessions SET last_active_at = ? WHERE id = ?", (now_ts, session_id)
        )

    def update_session_csrf(self, conn: sqlite3.Connection, session_id: int, csrf_token_hash: str) -> None:
        conn.execute(
            "UPDATE admin_sessions SET csrf_token_hash = ? WHERE id = ?", (csrf_token_hash, session_id)
        )

    def revoke_session(self, conn: sqlite3.Connection, session_id: int, now_ts: int) -> None:
        conn.execute(
            "UPDATE admin_sessions SET revoked_at = ? WHERE id = ?", (now_ts, session_id)
        )

    def revoke_all_sessions_for_admin(self, conn: sqlite3.Connection, admin_id: int, now_ts: int) -> None:
        conn.execute(
            "UPDATE admin_sessions SET revoked_at = ? WHERE admin_id = ? AND revoked_at IS NULL",
            (now_ts, admin_id),
        )


class AuditLogRepository:
    def append(
        self,
        conn: sqlite3.Connection,
        *,
        actor_id: int | None,
        actor_email: str,
        actor_role: str,
        action: str,
        target_type: str,
        target_id: str,
        summary: str,
        metadata: dict[str, Any] | None,
        ip_address: str,
        user_agent: str,
    ) -> None:
        conn.execute(
            """
            INSERT INTO audit_logs (
                actor_id, actor_email, actor_role, action, target_type, target_id,
                summary, metadata_json, ip_address, user_agent, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                actor_id,
                actor_email,
                actor_role,
                action,
                target_type,
                str(target_id),
                summary,
                json.dumps(metadata or {}),
                ip_address[:64],
                user_agent[:250],
                utc_now_iso(),
            ),
        )

    def list_logs(
        self,
        conn: sqlite3.Connection,
        *,
        action: str | None = None,
        actor: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        act = f"%{action.strip()}%" if action and action.strip() else None
        actor_like = f"%{actor.strip()}%" if actor and actor.strip() else None
        cnt = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM audit_logs
             WHERE (? IS NULL OR action LIKE ?)
               AND (? IS NULL OR LOWER(actor_email) LIKE LOWER(?))
            """,
            (act, act, actor_like, actor_like),
        ).fetchone()
        total = int(cnt["cnt"]) if cnt else 0
        rows = conn.execute(
            """
            SELECT * FROM audit_logs
             WHERE (? IS NULL OR action LIKE ?)
               AND (? IS NULL OR LOWER(actor_email) LIKE LOWER(?))
             ORDER BY id DESC LIMIT ? OFFSET ?
            """,
            (act, act, actor_like, actor_like, limit, offset),
        ).fetchall()
        items = [
            {
                "id": r["id"],
                "actorId": r["actor_id"],
                "actorEmail": r["actor_email"],
                "actorRole": r["actor_role"],
                "action": r["action"],
                "targetType": r["target_type"],
                "targetId": r["target_id"],
                "summary": r["summary"],
                "metadata": json.loads(r["metadata_json"] or "{}"),
                "ipAddress": r["ip_address"],
                "createdAt": r["created_at"],
            }
            for r in rows
        ]
        return items, total

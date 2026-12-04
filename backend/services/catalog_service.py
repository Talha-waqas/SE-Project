"""Catalog use cases for public browsing and admin inventory management."""

from __future__ import annotations

import sqlite3
from typing import Any

from backend.core.errors import ConflictError, NotFoundError, ValidationError
from backend.core.security import sanitize_slug
from backend.data.db import transaction
from backend.data.repositories import AuditLogRepository, CatalogRepository

ALLOWED_CATEGORIES = {"running", "training", "lifestyle", "limited"}
ALLOWED_BADGE_VARIANTS = {"default", "neon"}


class CatalogService:
    def __init__(self) -> None:
        self.repo = CatalogRepository()
        self.audit = AuditLogRepository()

    def list_public_products(
        self, conn: sqlite3.Connection, *, category: str | None = None, search: str | None = None
    ) -> list[dict[str, Any]]:
        if category and category != "all" and category not in ALLOWED_CATEGORIES:
            raise ValidationError(
                "Invalid category filter.",
                errors={"category": ["Choose running, training, lifestyle, limited, or all."]},
            )
        return self.repo.list_products(
            conn, include_inactive=False, category=category, search=search, limit=50, offset=0
        )

    def get_public_product(self, conn: sqlite3.Connection, slug: str) -> dict[str, Any]:
        product = self.repo.get_by_slug(conn, slug.strip().lower(), include_inactive=False)
        if not product:
            raise NotFoundError("Product not found.")
        return product

    def list_admin_products(
        self,
        conn: sqlite3.Connection,
        *,
        category: str | None = None,
        search: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict[str, Any]:
        limit = min(max(1, limit), 100)
        page = max(1, page)
        offset = (page - 1) * limit
        items = self.repo.list_products(
            conn, include_inactive=True, category=category, search=search, limit=limit, offset=offset
        )
        total = self.repo.count_products(
            conn, include_inactive=True, category=category, search=search
        )
        return {"items": items, "meta": {"page": page, "limit": limit, "total": total}}

    def create_product(
        self,
        conn: sqlite3.Connection,
        *,
        payload: dict[str, Any],
        actor: dict[str, Any],
        ip_address: str,
        user_agent: str,
    ) -> dict[str, Any]:
        validated = self._validate_product_payload(payload, partial=False)
        if self.repo.get_by_slug(conn, validated["slug"], include_inactive=True):
            raise ConflictError(
                "A product with this slug already exists.",
                errors={"slug": ["Choose a unique product slug."]},
            )

        with transaction(conn):
            created = self.repo.create_product(conn, validated)
            self.audit.append(
                conn,
                actor_id=actor["id"],
                actor_email=actor["email"],
                actor_role=actor["role"],
                action="product.create",
                target_type="product",
                target_id=str(created["id"]),
                summary=f"Created product {created['name']} ({created['slug']})",
                metadata={"slug": created["slug"], "priceCents": created["priceCents"]},
                ip_address=ip_address,
                user_agent=user_agent,
            )
            return created

    def update_product(
        self,
        conn: sqlite3.Connection,
        *,
        product_id: int,
        payload: dict[str, Any],
        actor: dict[str, Any],
        ip_address: str,
        user_agent: str,
    ) -> dict[str, Any]:
        existing = self.repo.get_by_id(conn, product_id)
        if not existing:
            raise NotFoundError("Product not found.")

        expected_version = payload.get("version")
        if expected_version is not None and not isinstance(expected_version, int):
            raise ValidationError("Invalid version.", errors={"version": ["Version must be an integer."]})

        validated = self._validate_product_payload(payload, partial=True)
        if not validated:
            raise ValidationError("No valid fields provided for update.")

        with transaction(conn):
            updated = self.repo.update_product(conn, product_id, validated, expected_version)
            if updated is None:
                raise ConflictError("Product was modified by another session. Reload and try again.")
            self.audit.append(
                conn,
                actor_id=actor["id"],
                actor_email=actor["email"],
                actor_role=actor["role"],
                action="product.update",
                target_type="product",
                target_id=str(product_id),
                summary=f"Updated product {updated['name']}",
                metadata={"changedFields": sorted(validated.keys())},
                ip_address=ip_address,
                user_agent=user_agent,
            )
            return updated

    def delete_product(
        self,
        conn: sqlite3.Connection,
        *,
        product_id: int,
        actor: dict[str, Any],
        ip_address: str,
        user_agent: str,
    ) -> None:
        existing = self.repo.get_by_id(conn, product_id)
        if not existing:
            raise NotFoundError("Product not found.")
        with transaction(conn):
            self.repo.delete_product(conn, product_id)
            self.audit.append(
                conn,
                actor_id=actor["id"],
                actor_email=actor["email"],
                actor_role=actor["role"],
                action="product.delete",
                target_type="product",
                target_id=str(product_id),
                summary=f"Removed/archived product {existing['name']} ({existing['slug']})",
                metadata={"slug": existing["slug"]},
                ip_address=ip_address,
                user_agent=user_agent,
            )

    def _validate_product_payload(self, payload: dict[str, Any], *, partial: bool) -> dict[str, Any]:
        allowed_keys = {
            "name",
            "slug",
            "category",
            "categoryLabel",
            "badge",
            "badgeVariant",
            "priceCents",
            "stockCount",
            "weightGrams",
            "description",
            "imageUrl",
            "sizes",
            "isFeatured",
            "isBestseller",
            "isActive",
            "version",
        }
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            raise ValidationError(
                "Unknown fields in request.",
                errors={k: ["Field is not permitted."] for k in sorted(unknown)},
            )

        errors: dict[str, list[str]] = {}
        out: dict[str, Any] = {}

        if not partial or "name" in payload:
            name = str(payload.get("name", "")).strip()
            if len(name) < 2 or len(name) > 120:
                errors["name"] = ["Name must be between 2 and 120 characters."]
            else:
                out["name"] = name

        if not partial:
            raw_slug = str(payload.get("slug") or payload.get("name") or "")
            slug = sanitize_slug(raw_slug)
            if len(slug) < 2 or len(slug) > 100:
                errors["slug"] = ["Provide a valid slug (letters, numbers, hyphens)."]
            else:
                out["slug"] = slug

        if not partial or "category" in payload:
            cat = str(payload.get("category", "")).strip().lower()
            if cat not in ALLOWED_CATEGORIES:
                errors["category"] = ["Category must be running, training, lifestyle, or limited."]
            else:
                out["category"] = cat

        if not partial or "categoryLabel" in payload:
            label = str(payload.get("categoryLabel", "")).strip()
            if len(label) < 2 or len(label) > 80:
                errors["categoryLabel"] = ["Category label must be 2 to 80 characters."]
            else:
                out["category_label"] = label

        if "badge" in payload or not partial:
            badge = payload.get("badge")
            if badge is None or str(badge).strip() == "":
                out["badge"] = None
            else:
                b = str(badge).strip()
                if len(b) > 30:
                    errors["badge"] = ["Badge must be 30 characters or fewer."]
                else:
                    out["badge"] = b

        if "badgeVariant" in payload or not partial:
            bv = str(payload.get("badgeVariant", "default")).strip().lower()
            if bv not in ALLOWED_BADGE_VARIANTS:
                errors["badgeVariant"] = ["Badge variant must be default or neon."]
            else:
                out["badge_variant"] = bv

        if not partial or "priceCents" in payload:
            raw_price = payload.get("priceCents")
            if not isinstance(raw_price, int) or isinstance(raw_price, bool) or raw_price <= 0 or raw_price > 10_000_000:
                errors["priceCents"] = ["Price in cents must be a positive integer."]
            else:
                out["price_cents"] = raw_price

        if not partial or "stockCount" in payload:
            raw_stock = payload.get("stockCount")
            if not isinstance(raw_stock, int) or isinstance(raw_stock, bool) or raw_stock < 0 or raw_stock > 100_000:
                errors["stockCount"] = ["Stock count must be 0 or greater."]
            else:
                out["stock_count"] = raw_stock

        if not partial or "weightGrams" in payload:
            raw_weight = payload.get("weightGrams", 200)
            if not isinstance(raw_weight, int) or isinstance(raw_weight, bool) or raw_weight <= 0 or raw_weight > 5000:
                errors["weightGrams"] = ["Weight in grams must be between 1 and 5000."]
            else:
                out["weight_grams"] = raw_weight

        if not partial or "description" in payload:
            desc = str(payload.get("description", "")).strip()
            if len(desc) < 10 or len(desc) > 1500:
                errors["description"] = ["Description must be 10 to 1500 characters."]
            else:
                out["description"] = desc

        if not partial or "imageUrl" in payload:
            img = str(payload.get("imageUrl", "")).strip()
            if not img.startswith("assets/") or ".." in img or len(img) > 200:
                errors["imageUrl"] = ["Image path must be a relative assets/ path."]
            else:
                out["image_url"] = img

        if not partial:
            out["specs"] = {"drop": "8mm", "upper": "Cyber-Knit", "midsole": "Bio-Foam"}
            out["colors"] = [
                {
                    "name": "Stealth Matte Black",
                    "theme": "black",
                    "hex": "#111111",
                    "mainAsset": out.get("image_url", "assets/hero_sneaker.png"),
                    "thumbs": [out.get("image_url", "assets/hero_sneaker.png")],
                }
            ]
            out["sizes"] = payload.get("sizes") or ["8", "8.5", "9", "9.5", "10", "10.5", "11", "12"]
        elif "sizes" in payload:
            sizes = payload["sizes"]
            if not isinstance(sizes, list) or not sizes or len(sizes) > 20:
                errors["sizes"] = ["Provide at least one valid size."]
            else:
                out["sizes"] = [str(s).strip() for s in sizes if str(s).strip()]

        for flag_in, flag_out in (
            ("isFeatured", "is_featured"),
            ("isBestseller", "is_bestseller"),
            ("isActive", "is_active"),
        ):
            if flag_in in payload:
                if not isinstance(payload[flag_in], bool):
                    errors[flag_in] = ["Must be true or false."]
                else:
                    out[flag_out] = payload[flag_in]

        if errors:
            raise ValidationError("Please review the product fields.", errors=errors)
        return out

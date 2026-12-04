"""Protected Admin RBAC operations API (/api/v1/admin/*)."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from backend.api.deps import (
    get_client_ip,
    get_db,
    get_user_agent,
    parse_json_object,
    require_admin_roles,
)
from backend.core.errors import ValidationError
from backend.core.security import ADMIN_ROLES
from backend.data.repositories import AdminRepository, AuditLogRepository, EngagementRepository
from backend.services.admin_auth_service import AdminAuthService
from backend.services.catalog_service import CatalogService
from backend.services.order_service import OrderService

api = Blueprint("admin_api", __name__)

_catalog = CatalogService()
_orders = OrderService()
_auth = AdminAuthService()
_engagement_repo = EngagementRepository()
_admin_repo = AdminRepository()
_audit_repo = AuditLogRepository()


@api.get("/api/v1/admin/metrics")
@require_admin_roles(ADMIN_ROLES)
def admin_metrics():
    conn = get_db()
    prod_row = conn.execute(
        "SELECT COUNT(*) AS total, COALESCE(SUM(stock_count), 0) AS total_units FROM products WHERE is_active = 1"
    ).fetchone()
    order_row = conn.execute(
        """
        SELECT COUNT(*) AS total_orders,
               COALESCE(SUM(CASE WHEN status != 'cancelled' THEN total_cents ELSE 0 END), 0) AS revenue_cents,
               COALESCE(SUM(CASE WHEN status = 'confirmed' THEN 1 ELSE 0 END), 0) AS pending_orders
          FROM orders
        """
    ).fetchone()
    sub_row = conn.execute(
        "SELECT COUNT(*) AS total_subs FROM newsletter_subscribers WHERE status = 'active'"
    ).fetchone()
    pre_row = conn.execute(
        "SELECT COUNT(*) AS total_preorders FROM preorders WHERE status = 'reserved'"
    ).fetchone()
    inq_row = conn.execute(
        "SELECT COUNT(*) AS open_inquiries FROM contact_inquiries WHERE status = 'open'"
    ).fetchone()
    status_rows = conn.execute(
        "SELECT status, COUNT(*) AS cnt FROM orders GROUP BY status ORDER BY cnt DESC"
    ).fetchall()
    recent_orders = conn.execute(
        "SELECT order_ref, customer_name, total_cents, status, created_at FROM orders ORDER BY id DESC LIMIT 5"
    ).fetchall()

    return (
        jsonify(
            {
                "totals": {
                    "activeProducts": int(prod_row["total"]),
                    "totalInventoryUnits": int(prod_row["total_units"]),
                    "totalOrders": int(order_row["total_orders"]),
                    "pendingOrders": int(order_row["pending_orders"]),
                    "revenueCents": int(order_row["revenue_cents"]),
                    "revenueFormatted": f"${int(order_row['revenue_cents']) / 100:,.2f}",
                    "activeSubscribers": int(sub_row["total_subs"]),
                    "activePreorders": int(pre_row["total_preorders"]),
                    "openInquiries": int(inq_row["open_inquiries"]),
                },
                "orderStatusBreakdown": [
                    {"status": r["status"], "count": int(r["cnt"])} for r in status_rows
                ],
                "recentOrders": [
                    {
                        "orderRef": r["order_ref"],
                        "customerName": r["customer_name"],
                        "totalFormatted": f"${r['total_cents'] / 100:.2f}",
                        "status": r["status"],
                        "createdAt": r["created_at"],
                    }
                    for r in recent_orders
                ],
            }
        ),
        200,
    )


@api.get("/api/v1/admin/products")
@require_admin_roles(ADMIN_ROLES)
def admin_list_products():
    page = request.args.get("page", default=1, type=int)
    limit = request.args.get("limit", default=20, type=int)
    category = request.args.get("category")
    search = request.args.get("q")
    return jsonify(_catalog.list_admin_products(get_db(), category=category, search=search, page=page, limit=limit)), 200


@api.post("/api/v1/admin/products")
@require_admin_roles(("SUPER_ADMIN", "EDITOR"), require_csrf=True)
def admin_create_product():
    payload = parse_json_object()
    created = _catalog.create_product(
        get_db(),
        payload=payload,
        actor=g.admin_ctx,
        ip_address=get_client_ip(),
        user_agent=get_user_agent(),
    )
    return jsonify({"item": created}), 201


@api.patch("/api/v1/admin/products/<int:product_id>")
@require_admin_roles(("SUPER_ADMIN", "EDITOR"), require_csrf=True)
def admin_update_product(product_id: int):
    payload = parse_json_object()
    updated = _catalog.update_product(
        get_db(),
        product_id=product_id,
        payload=payload,
        actor=g.admin_ctx,
        ip_address=get_client_ip(),
        user_agent=get_user_agent(),
    )
    return jsonify({"item": updated}), 200


@api.delete("/api/v1/admin/products/<int:product_id>")
@require_admin_roles(("SUPER_ADMIN",), require_csrf=True)
def admin_delete_product(product_id: int):
    # Step-up password verification required for destructive product deletion
    payload = parse_json_object()
    _auth.verify_step_up(get_db(), g.admin_ctx["id"], str(payload.get("confirmPassword") or ""))
    _catalog.delete_product(
        get_db(),
        product_id=product_id,
        actor=g.admin_ctx,
        ip_address=get_client_ip(),
        user_agent=get_user_agent(),
    )
    return jsonify({"ok": True}), 200


@api.get("/api/v1/admin/orders")
@require_admin_roles(ADMIN_ROLES)
def admin_list_orders():
    page = request.args.get("page", default=1, type=int)
    limit = request.args.get("limit", default=20, type=int)
    status = request.args.get("status")
    search = request.args.get("q")
    return jsonify(_orders.list_admin_orders(get_db(), status=status, search=search, page=page, limit=limit)), 200


@api.patch("/api/v1/admin/orders/<int:order_id>")
@require_admin_roles(("SUPER_ADMIN", "OPERATOR"), require_csrf=True)
def admin_update_order(order_id: int):
    payload = parse_json_object()
    status = str(payload.get("status") or "")
    updated = _orders.update_order_status(
        get_db(),
        order_id=order_id,
        status=status,
        actor=g.admin_ctx,
        ip_address=get_client_ip(),
        user_agent=get_user_agent(),
    )
    return jsonify({"order": updated}), 200


@api.get("/api/v1/admin/preorders")
@require_admin_roles(ADMIN_ROLES)
def admin_list_preorders():
    items = _engagement_repo.list_preorders(get_db(), limit=50, offset=0)
    return jsonify({"items": items}), 200


@api.get("/api/v1/admin/subscribers")
@require_admin_roles(ADMIN_ROLES)
def admin_list_subscribers():
    items = _engagement_repo.list_subscribers(get_db(), limit=100, offset=0)
    return jsonify({"items": items}), 200


@api.get("/api/v1/admin/inquiries")
@require_admin_roles(ADMIN_ROLES)
def admin_list_inquiries():
    items = _engagement_repo.list_inquiries(get_db(), limit=50, offset=0)
    return jsonify({"items": items}), 200


@api.get("/api/v1/admin/admins")
@require_admin_roles(("SUPER_ADMIN",))
def admin_list_admins():
    return jsonify({"items": _admin_repo.list_admins(get_db())}), 200


@api.post("/api/v1/admin/admins")
@require_admin_roles(("SUPER_ADMIN",), require_csrf=True)
def admin_create_admin():
    payload = parse_json_object()
    _auth.verify_step_up(get_db(), g.admin_ctx["id"], str(payload.get("confirmPassword") or ""))
    created = _auth.create_admin_account(
        get_db(),
        email=str(payload.get("email") or ""),
        full_name=str(payload.get("fullName") or ""),
        raw_secret=str(payload.get("password") or ""),
        role=str(payload.get("role") or ""),
        actor=g.admin_ctx,
        ip_address=get_client_ip(),
        user_agent=get_user_agent(),
    )
    return jsonify({"admin": created}), 201


@api.get("/api/v1/admin/audit-logs")
@require_admin_roles(("SUPER_ADMIN",))
def admin_list_audit_logs():
    page = request.args.get("page", default=1, type=int)
    limit = min(max(1, request.args.get("limit", default=40, type=int)), 100)
    page = max(1, page)
    action = request.args.get("action")
    actor = request.args.get("actor")
    if page < 1:
        raise ValidationError("Page must be >= 1.")
    items, total = _audit_repo.list_logs(
        get_db(), action=action, actor=actor, limit=limit, offset=(page - 1) * limit
    )
    return jsonify({"items": items, "meta": {"page": page, "limit": limit, "total": total}}), 200

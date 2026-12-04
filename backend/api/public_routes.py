"""Public storefront REST API (/api/v1/*)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.api.deps import enforce_same_origin, get_client_ip, get_db, parse_json_object
from backend.core.rate_limit import check_rate_limit
from backend.data.db import transaction
from backend.services.catalog_service import CatalogService
from backend.services.engagement_service import EngagementService
from backend.services.order_service import OrderService

api = Blueprint("public_api", __name__)

_catalog = CatalogService()
_orders = OrderService()
_engagement = EngagementService()


@api.get("/api/v1/products")
def list_products():
    category = request.args.get("category")
    search = request.args.get("q")
    items = _catalog.list_public_products(get_db(), category=category, search=search)
    return jsonify({"items": items, "count": len(items)}), 200


@api.get("/api/v1/products/<slug>")
def get_product(slug: str):
    item = _catalog.get_public_product(get_db(), slug)
    return jsonify({"item": item}), 200


@api.post("/api/v1/promo/validate")
def validate_promo():
    enforce_same_origin()
    payload = parse_json_object()
    code = str(payload.get("promoCode") or "")
    subtotal = payload.get("subtotalCents", 0)
    if not isinstance(subtotal, int) or isinstance(subtotal, bool) or subtotal < 0:
        subtotal = 0
    result = _orders.validate_promo(get_db(), code, subtotal)
    return jsonify({"promo": result}), 200


@api.post("/api/v1/orders")
def create_order():
    enforce_same_origin()
    conn = get_db()
    ip = get_client_ip()
    with transaction(conn):
        check_rate_limit(conn, bucket=f"public_order:{ip}", limit=15, window_seconds=900)

    payload = parse_json_object()
    idem_key = request.headers.get("Idempotency-Key")
    order, replayed = _orders.create_order(conn, payload=payload, idempotency_key=idem_key)
    status_code = 200 if replayed else 201
    return jsonify({"order": order, "idempotentReplay": replayed}), status_code


@api.post("/api/v1/orders/track")
def track_order():
    enforce_same_origin()
    conn = get_db()
    ip = get_client_ip()
    with transaction(conn):
        check_rate_limit(conn, bucket=f"public_track:{ip}", limit=20, window_seconds=900)

    payload = parse_json_object()
    summary = _orders.track_order(
        conn,
        order_ref=str(payload.get("orderRef") or ""),
        email=str(payload.get("email") or ""),
    )
    return jsonify({"order": summary}), 200


@api.post("/api/v1/preorders")
def create_preorder():
    enforce_same_origin()
    conn = get_db()
    ip = get_client_ip()
    with transaction(conn):
        check_rate_limit(conn, bucket=f"public_preorder:{ip}", limit=10, window_seconds=900)

    payload = parse_json_object()
    preorder = _engagement.create_preorder(conn, payload)
    return jsonify({"preorder": preorder}), 201


@api.post("/api/v1/newsletter")
def subscribe_newsletter():
    enforce_same_origin()
    conn = get_db()
    ip = get_client_ip()
    with transaction(conn):
        check_rate_limit(conn, bucket=f"public_newsletter:{ip}", limit=15, window_seconds=900)

    payload = parse_json_object()
    subscriber = _engagement.subscribe_newsletter(conn, payload)
    return jsonify({"subscriber": subscriber}), 201


@api.post("/api/v1/contact")
def create_contact():
    enforce_same_origin()
    conn = get_db()
    ip = get_client_ip()
    with transaction(conn):
        check_rate_limit(conn, bucket=f"public_contact:{ip}", limit=10, window_seconds=900)

    payload = parse_json_object()
    inquiry = _engagement.create_inquiry(conn, payload)
    return jsonify({"inquiry": inquiry}), 201

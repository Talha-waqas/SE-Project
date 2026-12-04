"""Integration tests for public storefront API, server-side pricing, idempotency, and anti-abuse."""

from __future__ import annotations

import uuid


def test_catalog_and_product_detail(client):
    res = client.get("/api/v1/products")
    assert res.status_code == 200
    items = res.get_json()["items"]
    assert len(items) >= 6

    single = client.get("/api/v1/products/aero-swift-pro")
    assert single.status_code == 200
    assert single.get_json()["item"]["priceCents"] == 18900

    missing = client.get("/api/v1/products/non-existent-shoe")
    assert missing.status_code == 404


def test_promo_validation_and_checkout_server_pricing_and_idempotency(client):
    promo = client.post(
        "/api/v1/promo/validate",
        json={"promoCode": "VELOCITY20", "subtotalCents": 18900},
        headers={"Origin": "http://localhost"},
    )
    assert promo.status_code == 200
    assert promo.get_json()["promo"]["discountPercent"] == 20

    idem_key = str(uuid.uuid4())
    payload = {
        "customerName": "Jordan Taylor",
        "customerEmail": "jordan@example.com",
        "customerPhone": "+1 555 234 5678",
        "shippingAddress": "742 Evergreen Terrace",
        "shippingCity": "Portland",
        "shippingState": "OR",
        "shippingZip": "97201",
        "promoCode": "VELOCITY20",
        "cardBrand": "Visa",
        "cardLast4": "4242",
        "paymentToken": "tok_demo_4242_abcdef1234567890",
        "items": [{"slug": "aero-swift-pro", "size": "US 9", "quantity": 2}],
    }
    first = client.post(
        "/api/v1/orders",
        json=payload,
        headers={"Origin": "http://localhost", "Idempotency-Key": idem_key},
    )
    assert first.status_code == 201
    order = first.get_json()["order"]
    # 2 * 18900 = 37800; 20% off = 7560; taxable = 30240; 8% tax = 2419; total = 32659
    assert order["subtotalCents"] == 37800
    assert order["discountCents"] == 7560
    assert order["taxCents"] == 2419
    assert order["totalCents"] == 32659
    assert order["orderRef"].startswith("VEL-")

    # Replay with same Idempotency-Key returns same order without double-charging or double-decrementing stock
    replay = client.post(
        "/api/v1/orders",
        json=payload,
        headers={"Origin": "http://localhost", "Idempotency-Key": idem_key},
    )
    assert replay.status_code == 200
    assert replay.get_json()["idempotentReplay"] is True
    assert replay.get_json()["order"]["orderRef"] == order["orderRef"]

    # Stock was decremented once (32 -> 30)
    prod = client.get("/api/v1/products/aero-swift-pro").get_json()["item"]
    assert prod["stockCount"] == 30

    # Order tracking requires both orderRef and matching email (anti-enumeration)
    track_ok = client.post(
        "/api/v1/orders/track",
        json={"orderRef": order["orderRef"], "email": "jordan@example.com"},
        headers={"Origin": "http://localhost"},
    )
    assert track_ok.status_code == 200
    assert track_ok.get_json()["order"]["status"] == "confirmed"

    track_wrong_email = client.post(
        "/api/v1/orders/track",
        json={"orderRef": order["orderRef"], "email": "other@example.com"},
        headers={"Origin": "http://localhost"},
    )
    assert track_wrong_email.status_code == 404


def test_newsletter_preorder_contact_and_honeypot(client):
    sub = client.post(
        "/api/v1/newsletter",
        json={"email": "runner@example.com"},
        headers={"Origin": "http://localhost"},
    )
    assert sub.status_code == 201

    pre = client.post(
        "/api/v1/preorders",
        json={"fullName": "Alex Rivera", "email": "alex@example.com", "shoeSize": "10", "productSlug": "velocity-v-max-fusion"},
        headers={"Origin": "http://localhost"},
    )
    assert pre.status_code == 201
    assert pre.get_json()["preorder"]["preorderRef"].startswith("PRE-")

    contact = client.post(
        "/api/v1/contact",
        json={"name": "Alex Rivera", "email": "alex@example.com", "topic": "Sizing & Fit", "message": "How does the toe box fit for marathon width?"},
        headers={"Origin": "http://localhost"},
    )
    assert contact.status_code == 201

    # Honeypot trap rejects automated submissions
    bot = client.post(
        "/api/v1/newsletter",
        json={"email": "bot@example.com", "company": "SpamCorp"},
        headers={"Origin": "http://localhost"},
    )
    assert bot.status_code == 422

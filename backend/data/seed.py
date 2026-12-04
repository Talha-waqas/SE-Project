"""Idempotent catalog and promo-code seed data (never contains admin credentials)."""

from __future__ import annotations

import json
import sqlite3

from backend.data.db import transaction, utc_now_iso

INITIAL_PRODUCTS = [
    {
        "slug": "aero-swift-pro",
        "name": "Aero Swift Pro",
        "category": "running",
        "category_label": "Running / Performance",
        "badge": "Bestseller",
        "badge_variant": "default",
        "price_cents": 18900,
        "stock_count": 32,
        "weight_grams": 192,
        "description": (
            "Engineered with responsive aero-mesh and dynamic shock-absorbing heels. "
            "Built for breaking long-distance records without hot spots."
        ),
        "specs": {
            "drop": "8mm",
            "upper": "Aero-Knit Monofilament",
            "midsole": "Nitrogen-Infused Bio-Foam",
            "outsole": "Mapped High-Abrasion Rubber",
        },
        "colors": [
            {
                "name": "Electric Cyan Blue",
                "theme": "blue",
                "hex": "#00f5ff",
                "mainAsset": "assets/sneaker_2.png",
                "thumbs": ["assets/sneaker_2.png", "assets/sneaker_1.png", "assets/hero_sneaker.png"],
            },
            {
                "name": "Stealth Matte Black",
                "theme": "black",
                "hex": "#111111",
                "mainAsset": "assets/hero_sneaker.png",
                "thumbs": ["assets/hero_sneaker.png", "assets/sneaker_2.png", "assets/sneaker_1.png"],
            },
        ],
        "sizes": ["8", "8.5", "9", "9.5", "10", "10.5", "11", "12"],
        "image_url": "assets/sneaker_2.png",
        "is_featured": 1,
        "is_bestseller": 0,
    },
    {
        "slug": "pulse-x-trainer",
        "name": "Pulse X Trainer",
        "category": "training",
        "category_label": "Gym / CrossFit",
        "badge": "New",
        "badge_variant": "neon",
        "price_cents": 15900,
        "stock_count": 40,
        "weight_grams": 248,
        "description": (
            "Features ultra-grip soles and a wide platform foundation for rock-solid lateral "
            "stability during heavy lifts and explosive box jumps."
        ),
        "specs": {
            "drop": "4mm",
            "upper": "Reinforced Ballistic Knit",
            "midsole": "Dual-Density Heel Stabilizer",
            "outsole": "360-Degree Gym Grip Rubber",
        },
        "colors": [
            {
                "name": "Volt Cyber Green",
                "theme": "green",
                "hex": "#ccff00",
                "mainAsset": "assets/sneaker_1.png",
                "thumbs": ["assets/sneaker_1.png", "assets/hero_sneaker.png", "assets/sneaker_2.png"],
            },
            {
                "name": "Electric Cyan Blue",
                "theme": "blue",
                "hex": "#00f5ff",
                "mainAsset": "assets/sneaker_2.png",
                "thumbs": ["assets/sneaker_2.png", "assets/sneaker_1.png", "assets/hero_sneaker.png"],
            },
        ],
        "sizes": ["8", "8.5", "9", "9.5", "10", "10.5", "11", "12"],
        "image_url": "assets/sneaker_1.png",
        "is_featured": 1,
        "is_bestseller": 0,
    },
    {
        "slug": "urban-grid-jogger",
        "name": "Urban Grid Jogger",
        "category": "lifestyle",
        "category_label": "Lifestyle / Streetwear",
        "badge": None,
        "badge_variant": "default",
        "price_cents": 14500,
        "stock_count": 28,
        "weight_grams": 235,
        "description": (
            "A hybrid sneaker combining structured suede overlays with futuristic underfoot cushioning. "
            "Designed for all-day urban exploration."
        ),
        "specs": {
            "drop": "9mm",
            "upper": "Recycled Micro-Suede & Mesh",
            "midsole": "Plush Bio-EVA Cushion",
            "outsole": "Street-Grip Compound",
        },
        "colors": [
            {
                "name": "Stealth Matte Black",
                "theme": "black",
                "hex": "#111111",
                "mainAsset": "assets/hero_sneaker.png",
                "thumbs": ["assets/hero_sneaker.png", "assets/sneaker_1.png", "assets/sneaker_2.png"],
            }
        ],
        "sizes": ["8", "8.5", "9", "9.5", "10", "10.5", "11", "12"],
        "image_url": "assets/hero_sneaker.png",
        "is_featured": 1,
        "is_bestseller": 0,
    },
    {
        "slug": "v-apex-01",
        "name": "V-Apex 01",
        "category": "running",
        "category_label": "Road Run",
        "badge": "Top Rated",
        "badge_variant": "default",
        "price_cents": 21000,
        "stock_count": 19,
        "weight_grams": 184,
        "description": (
            "Carbon fiber-plated speed shoe built for marathon and road race dominance "
            "with snappy toe-off geometry."
        ),
        "specs": {
            "drop": "8mm",
            "upper": "Vapor-Weave Translucent Mesh",
            "midsole": "Full-Length Carbon Plate + Supercritical Foam",
            "outsole": "Lightweight Micro-Waffle",
        },
        "colors": [
            {
                "name": "Volt Cyber Green",
                "theme": "green",
                "hex": "#ccff00",
                "mainAsset": "assets/sneaker_1.png",
                "thumbs": ["assets/sneaker_1.png", "assets/sneaker_2.png", "assets/hero_sneaker.png"],
            }
        ],
        "sizes": ["8", "8.5", "9", "9.5", "10", "10.5", "11", "12"],
        "image_url": "assets/sneaker_1.png",
        "is_featured": 0,
        "is_bestseller": 1,
    },
    {
        "slug": "volt-cloud-cruiser",
        "name": "Volt Cloud-Cruiser",
        "category": "running",
        "category_label": "Recovery / Jogging",
        "badge": None,
        "badge_variant": "default",
        "price_cents": 17500,
        "stock_count": 36,
        "weight_grams": 228,
        "description": (
            "Maximum cushion recovery trainer engineered for daily mileage without joint strain."
        ),
        "specs": {
            "drop": "10mm",
            "upper": "Breathable 3D Warp Knit",
            "midsole": "High-Stack Dynamo Impulse Foam",
            "outsole": "Segmented Flex Rubber",
        },
        "colors": [
            {
                "name": "Electric Cyan Blue",
                "theme": "blue",
                "hex": "#00f5ff",
                "mainAsset": "assets/sneaker_2.png",
                "thumbs": ["assets/sneaker_2.png", "assets/hero_sneaker.png", "assets/sneaker_1.png"],
            }
        ],
        "sizes": ["8", "8.5", "9", "9.5", "10", "10.5", "11", "12"],
        "image_url": "assets/sneaker_2.png",
        "is_featured": 0,
        "is_bestseller": 1,
    },
    {
        "slug": "phantom-trail",
        "name": "Phantom Trail",
        "category": "running",
        "category_label": "Trail Running",
        "badge": "Carbon-Plated",
        "badge_variant": "default",
        "price_cents": 19500,
        "stock_count": 22,
        "weight_grams": 256,
        "description": (
            "Water-repellent trail specialist featuring multi-depth V-Grip lugs and ballistic ripstop mesh."
        ),
        "specs": {
            "drop": "6mm",
            "upper": "Hydro-Shield Ballistic Mesh",
            "midsole": "Rock-Plate + Bio-Foam Core",
            "outsole": "5mm Multi-Directional V-Grip Lugs",
        },
        "colors": [
            {
                "name": "Stealth Matte Black",
                "theme": "black",
                "hex": "#111111",
                "mainAsset": "assets/hero_sneaker.png",
                "thumbs": ["assets/hero_sneaker.png", "assets/sneaker_2.png", "assets/sneaker_1.png"],
            }
        ],
        "sizes": ["8", "8.5", "9", "9.5", "10", "10.5", "11", "12"],
        "image_url": "assets/hero_sneaker.png",
        "is_featured": 0,
        "is_bestseller": 1,
    },
    {
        "slug": "velocity-v-max-fusion",
        "name": "Velocity V-Max Fusion",
        "category": "limited",
        "category_label": "Limited Edition Release",
        "badge": "Limited",
        "badge_variant": "neon",
        "price_cents": 24500,
        "stock_count": 15,
        "weight_grams": 180,
        "description": (
            "Engineered for the absolute elite. Constructed using transparent monofilament mesh "
            "and our reactive gas-infused bio-foam midsole, combined with a double-density curved carbon plate "
            "to maximize kinetic conversion."
        ),
        "specs": {
            "drop": "8mm",
            "upper": "Monofilament Dynamic Cyber-Knit",
            "midsole": "Gas-Infused Bio-Polyurethane + Dual Carbon Plates",
            "outsole": "Geometric Mapped Multi-Grip Rubber",
        },
        "colors": [
            {
                "name": "Stealth Matte Black",
                "theme": "black",
                "hex": "#111111",
                "mainAsset": "assets/hero_sneaker.png",
                "thumbs": ["assets/hero_sneaker.png", "assets/sneaker_1.png", "assets/sneaker_2.png"],
            },
            {
                "name": "Volt Cyber Green",
                "theme": "green",
                "hex": "#ccff00",
                "mainAsset": "assets/sneaker_1.png",
                "thumbs": ["assets/sneaker_1.png", "assets/hero_sneaker.png", "assets/sneaker_2.png"],
            },
            {
                "name": "Electric Cyan Blue",
                "theme": "blue",
                "hex": "#00f5ff",
                "mainAsset": "assets/sneaker_2.png",
                "thumbs": ["assets/sneaker_2.png", "assets/sneaker_1.png", "assets/hero_sneaker.png"],
            },
        ],
        "sizes": ["8", "8.5", "9", "9.5", "10", "10.5", "11", "12"],
        "image_url": "assets/hero_sneaker.png",
        "is_featured": 0,
        "is_bestseller": 0,
    },
]


def seed_initial_data(conn: sqlite3.Connection) -> None:
    """Seed initial sneakers and promo codes idempotently."""
    now = utc_now_iso()
    with transaction(conn):
        for item in INITIAL_PRODUCTS:
            conn.execute(
                """
                INSERT OR IGNORE INTO products (
                    slug, name, category, category_label, badge, badge_variant,
                    price_cents, stock_count, weight_grams, description,
                    specs_json, colors_json, sizes_json, image_url,
                    is_featured, is_bestseller, is_active, version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1, ?, ?)
                """,
                (
                    item["slug"],
                    item["name"],
                    item["category"],
                    item["category_label"],
                    item["badge"],
                    item["badge_variant"],
                    item["price_cents"],
                    item["stock_count"],
                    item["weight_grams"],
                    item["description"],
                    json.dumps(item["specs"]),
                    json.dumps(item["colors"]),
                    json.dumps(item["sizes"]),
                    item["image_url"],
                    item["is_featured"],
                    item["is_bestseller"],
                    now,
                    now,
                ),
            )

        conn.execute(
            """
            INSERT OR IGNORE INTO promo_codes (code, discount_percent, is_active, usage_count, created_at)
            VALUES (?, ?, 1, 0, ?)
            """,
            ("VELOCITY20", 20, now),
        )

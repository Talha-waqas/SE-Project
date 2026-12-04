# AGENTS.md - Velocity Footwear Project Operating Contract

## 1. Architecture & Stack

- **Frontend (Presentation Tier):** Semantic HTML5 (`index.html`, `product.html`, `checkout.html`), mobile-first CSS (`styles.css`), and vanilla ES modules/scripts (`app.js`) plus vendored pinned Lucide (`assets/vendor/lucide.min.js`). Zero inline event handlers (`onclick`, `onsubmit`), zero emojis, zero client-side admin secrets.
- **Backend (Application & Data Tiers):** Python 3 + Flask 3 (`backend/`), SQLite with parameterized queries (`backend/data/`), Argon2id password hashing (`argon2-cffi`), server-backed `HttpOnly` sessions, CSRF protection, and append-only `audit_logs`.
- **Dependency Direction:** `Presentation (HTML/JS/templates) -> Application (backend/api -> backend/services) -> Data (backend/data)`.

## 2. Security & Secret Rules

1. Never commit `.env`, `instance/*.db`, or real credentials. Use `.env.example` for template config only.
2. Startup configuration (`backend/core/config.py`) fails closed if `SESSION_SECRET` is missing or shorter than 32 characters.
3. Never trust client-supplied prices, discounts, totals, or roles. All checkout pricing and promo calculations run on the server.
4. Never store or transmit raw payment card numbers (PAN) or CVV values to the backend database or logs.
5. Every `/api/v1/admin/*` route (except `/api/v1/admin/auth/login`) requires an active server-side session, `Cache-Control: no-store`, CSRF verification on mutations, and explicit RBAC role authorization (`SUPER_ADMIN`, `EDITOR`, `OPERATOR`, `VIEWER`).
6. Bootstrap initial `SUPER_ADMIN` only via `python -m backend.cli bootstrap-admin` reading `ADMIN_INITIAL_EMAIL` and `ADMIN_INITIAL_PASSWORD_HASH` (or interactive prompt), never hardcoded defaults.

## 3. Verification Commands

- Run tests: `.\.venv\Scripts\python.exe -m pytest -q`
- Run dependency audit: `python C:\Users\DELL\.gemini\config\plugins\unified-vibe-web-builder\skills\unified-vibe-web-builder\scripts\check_dependencies.py .`
- Run full quality & security suite: `python C:\Users\DELL\.gemini\config\plugins\unified-vibe-web-builder\skills\unified-vibe-web-builder\scripts\run_all_audits.py .`

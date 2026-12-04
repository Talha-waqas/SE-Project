# ADR 0001: Flask Backend, SQLite Persistence, and Admin Security Architecture

- **Date:** 2026-12-04
- **Status:** Accepted

## Context

Velocity™ began as a static HTML/CSS/JS sneaker storefront (`index.html`, `product.html`, `checkout.html`, `app.js`, `styles.css`). Cart state lived in `localStorage`, checkout was a client-only mock, newsletter/pre-order buttons used `alert()`, and there was no persistence, server-side price verification, or operations dashboard. The user requested polishing and securing the website and creating a Flask backend.

## Decision

1. **Backend Runtime — Python + Flask 3.1.3:** Flask is already adopted in the workspace environment and provides a minimal, low-dependency WSGI surface with explicit routing, Jinja2 server templates for `/admin/login` and `/admin/*`, and clean three-tier separation (`backend/api` -> `backend/services` -> `backend/data`).
2. **Database — SQLite (stdlib `sqlite3`) with WAL mode:** Relational ACID transactions, foreign keys, `CHECK` constraints, and atomic stock updates (`UPDATE products SET stock_count = stock_count - ? WHERE id = ? AND stock_count >= ?`) with zero external DB server setup for local/single-node deployment. Schema changes are tracked in `backend/data/schema.sql`.
3. **Authentication & RBAC — Argon2id (`argon2-cffi`) + Server Sessions:** Admin passwords are hashed with Argon2id. Sessions are stored hashed (SHA-256 of cryptographically random tokens) in `admin_sessions`, issued in `HttpOnly`, `SameSite=Lax` cookies (`Secure` when HTTPS/production), paired with per-session CSRF tokens (`X-CSRF-Token`), SQLite-backed rate limiting, and append-only `audit_logs`.
4. **Frontend Integration — Progressive Enhancement & Strict CSP:** Remove `unpkg.com/lucide@latest` CDN script and vendor `lucide@1.77.0` locally (`assets/vendor/lucide.min.js`). Remove inline `onclick`/`onsubmit` handlers so strict `Content-Security-Policy` (`script-src 'self'`) can be enforced across all pages.

## Consequences

- Single-origin serving (`http://127.0.0.1:5000`) eliminates cross-origin cookie friction while keeping strict `Origin`/`Referer` and CSRF checks.
- No payment card PAN or CVV is ever transmitted to or persisted by Flask; checkout uses a demo client-side tokenization step sending only `cardBrand`, `cardLast4`, and a synthetic token reference.
- If scaled horizontally across multiple nodes later, SQLite and the SQLite rate limiter should be swapped for PostgreSQL and Redis behind the repository boundary.

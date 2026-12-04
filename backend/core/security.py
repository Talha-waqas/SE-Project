"""Cryptographic password hashing (Argon2id), token digests, CSRF, and origin guards."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from urllib.parse import urlparse

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_ARGON2_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# Lazily initialized Argon2id hash for constant-time missing-user verification
_DUMMY_ARGON2_HASH: str | None = None

ADMIN_ROLES = ("SUPER_ADMIN", "EDITOR", "OPERATOR", "VIEWER")


def hash_secret_credential(plain_value: str) -> str:
    """Hash a user or admin credential with Argon2id."""
    return _ARGON2_HASHER.hash(plain_value)


def verify_secret_credential(stored_hash: str, candidate: str) -> bool:
    """Verify a candidate credential against an Argon2id hash."""
    if not stored_hash or not candidate:
        return False
    try:
        return bool(_ARGON2_HASHER.verify(stored_hash, candidate))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def dummy_credential_verify(candidate: str) -> None:
    """Execute a full Argon2id verification against a dummy hash to prevent user-enumeration timing leaks."""
    global _DUMMY_ARGON2_HASH
    try:
        if _DUMMY_ARGON2_HASH is None:
            _DUMMY_ARGON2_HASH = _ARGON2_HASHER.hash("Velocity!TimingGuard#9921")
        _ARGON2_HASHER.verify(_DUMMY_ARGON2_HASH, candidate or "dummy")
    except Exception:
        pass


def needs_credential_rehash(stored_hash: str) -> bool:
    return _ARGON2_HASHER.check_needs_rehash(stored_hash)


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a URL-safe cryptographically random token."""
    return secrets.token_urlsafe(nbytes)


def digest_opaque_token(raw_token: str) -> str:
    """One-way SHA-256 hex digest for high-entropy random session/CSRF tokens."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def sign_form_timestamp(secret: str, issued_at: int) -> str:
    """Sign an integer epoch timestamp for lightweight anti-bot form timing checks."""
    msg = str(issued_at).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"{issued_at}.{sig}"


def verify_form_timestamp(secret: str, token: str, now_ts: int, min_seconds: int = 1, max_age: int = 86400) -> bool:
    """Verify a signed form timestamp is valid, not too fast (< min_seconds), and not stale."""
    if not token or "." not in token:
        return False
    raw_ts, _, sig = token.partition(".")
    if not raw_ts.isdigit():
        return False
    issued_at = int(raw_ts)
    expected = hmac.new(secret.encode("utf-8"), raw_ts.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return False
    elapsed = now_ts - issued_at
    return min_seconds <= elapsed <= max_age


def extract_origin(url_value: str | None) -> str | None:
    if not url_value:
        return None
    parsed = urlparse(url_value.strip())
    if not parsed.scheme or not parsed.netloc:
        return None
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def is_same_origin_request(
    origin_header: str | None,
    referer_header: str | None,
    host_url: str,
    allowed_origins: tuple[str, ...],
) -> bool:
    """Check that browser-sent Origin or Referer matches allowed server origins or the request host."""
    host_origin = extract_origin(host_url)
    valid = {o.lower().rstrip("/") for o in allowed_origins}
    if host_origin:
        valid.add(host_origin)

    if origin_header:
        return origin_header.strip().lower().rstrip("/") in valid
    if referer_header:
        ref_origin = extract_origin(referer_header)
        return bool(ref_origin and ref_origin in valid)
    return True


def has_crlf(value: str) -> bool:
    return "\r" in value or "\n" in value or "\x00" in value


def validate_credential_strength(candidate: str) -> list[str]:
    """Enforce baseline length and breach-resistant minimum rules without composition theater."""
    errs: list[str] = []
    if len(candidate) < 12:
        errs.append("Must be at least 12 characters long.")
    if len(candidate) > 128:
        errs.append("Must be 128 characters or fewer.")
    lowered = candidate.strip().lower()
    if lowered in {
        "password1234",
        "administrator",
        "velocity1234",
        "qwerty123456",
        "123456789012",
        "letmein12345",
    }:
        errs.append("Choose a less predictable passphrase.")
    return errs


def sanitize_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", value.strip().lower()).strip("-")
    return re.sub(r"-{2,}", "-", slug)

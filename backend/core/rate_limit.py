"""SQLite-backed sliding-window rate limiter."""

from __future__ import annotations

import sqlite3
import time

from backend.core.errors import RateLimitError


def check_rate_limit(
    conn: sqlite3.Connection,
    *,
    bucket: str,
    limit: int,
    window_seconds: int,
    now_ts: int | None = None,
) -> None:
    """Increment and enforce a rate-limit bucket inside SQLite."""
    now = int(now_ts if now_ts is not None else time.time())
    window_start = now - (now % window_seconds)

    # Prune expired buckets opportunistically
    cutoff = window_start - (window_seconds * 4)
    conn.execute("DELETE FROM rate_limits WHERE window_start < ?", (cutoff,))

    row = conn.execute(
        "SELECT count FROM rate_limits WHERE bucket_key = ? AND window_start = ?",
        (bucket, window_start),
    ).fetchone()

    current = int(row["count"]) if row else 0
    if current >= limit:
        retry_after = max(1, (window_start + window_seconds) - now)
        raise RateLimitError(retry_after=retry_after)

    if row:
        conn.execute(
            "UPDATE rate_limits SET count = count + 1 WHERE bucket_key = ? AND window_start = ?",
            (bucket, window_start),
        )
    else:
        conn.execute(
            "INSERT INTO rate_limits (bucket_key, window_start, count) VALUES (?, ?, 1)",
            (bucket, window_start),
        )

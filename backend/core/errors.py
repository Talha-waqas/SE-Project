"""Central RFC 9457-aligned error hierarchy and Flask error response helpers."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base application exception mapped to a safe JSON error envelope."""

    status_code: int = 500
    code: str = "internal_error"
    title: str = "Internal server error"
    problem_type: str = "https://velocity.local/problems/internal-error"

    def __init__(
        self,
        title: str | None = None,
        *,
        status_code: int | None = None,
        code: str | None = None,
        errors: dict[str, list[str]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(title or self.title)
        if title is not None:
            self.title = title
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code
        self.errors = errors
        self.headers = headers or {}


class BadRequestError(AppError):
    status_code = 400
    code = "bad_request"
    title = "Malformed request"
    problem_type = "https://velocity.local/problems/bad-request"


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"
    title = "Authentication required"
    problem_type = "https://velocity.local/problems/unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"
    title = "Permission denied"
    problem_type = "https://velocity.local/problems/forbidden"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    title = "Resource not found"
    problem_type = "https://velocity.local/problems/not-found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    title = "Resource conflict"
    problem_type = "https://velocity.local/problems/conflict"


class PayloadTooLargeError(AppError):
    status_code = 413
    code = "payload_too_large"
    title = "Request payload exceeds allowed size"
    problem_type = "https://velocity.local/problems/payload-too-large"


class ValidationError(AppError):
    status_code = 422
    code = "validation_failed"
    title = "Validation failed"
    problem_type = "https://velocity.local/problems/validation"


class RateLimitError(AppError):
    status_code = 429
    code = "rate_limited"
    title = "Too many requests"
    problem_type = "https://velocity.local/problems/rate-limited"

    def __init__(self, retry_after: int, title: str | None = None) -> None:
        super().__init__(
            title or f"Too many attempts. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(max(1, retry_after))},
        )
        self.retry_after = max(1, retry_after)


def build_error_payload(
    *,
    problem_type: str,
    title: str,
    status: int,
    code: str,
    request_id: str,
    errors: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "type": problem_type,
        "title": title,
        "status": status,
        "code": code,
        "requestId": request_id,
    }
    if errors:
        payload["errors"] = errors
    return payload

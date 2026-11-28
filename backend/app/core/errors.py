"""Domain error hierarchy and HTTP error response normalization."""

from typing import Any


class AppError(Exception):
    """Base application exception mapped to structured JSON errors."""

    status_code: int = 500
    code: str = "internal_error"
    retryable: bool = False

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
        retryable: bool | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        if retryable is not None:
            self.retryable = retryable
        self.details = details or {}


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ValidationAppError(AppError):
    status_code = 422
    code = "validation_error"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class UnsupportedCapabilityError(AppError):
    status_code = 400
    code = "unsupported_capability"


class RateLimitError(AppError):
    status_code = 429
    code = "rate_limited"
    retryable = True

    def __init__(self, message: str, retry_after_seconds: int = 60) -> None:
        super().__init__(message, details={"retry_after_seconds": retry_after_seconds})
        self.retry_after_seconds = retry_after_seconds


class TransientProviderError(AppError):
    status_code = 502
    code = "transient_provider_error"
    retryable = True


class SSRFBlockedError(ValidationAppError):
    code = "ssrf_blocked"

"""Domain and HTTP exception hierarchy for SaathRide."""

from typing import Any


class SaathRideError(Exception):
    """Base application exception mapped to structured HTTP error responses."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details or {}


class AuthenticationError(SaathRideError):
    status_code = 401
    error_code = "AUTHENTICATION_FAILED"


class AuthorizationError(SaathRideError):
    status_code = 403
    error_code = "FORBIDDEN"


class AccountStatusError(SaathRideError):
    status_code = 403
    error_code = "ACCOUNT_NOT_ACTIVE"


class ValidationError(SaathRideError):
    status_code = 422
    error_code = "VALIDATION_ERROR"


class NotFoundError(SaathRideError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(SaathRideError):
    status_code = 409
    error_code = "CONFLICT"


class ExternalServiceError(SaathRideError):
    status_code = 502
    error_code = "EXTERNAL_SERVICE_ERROR"


class RateLimitError(SaathRideError):
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"

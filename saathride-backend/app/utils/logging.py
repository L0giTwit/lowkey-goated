"""Structured logging and sensitive data masking powered by AWS Lambda Powertools."""

import re
from typing import Any

from aws_lambda_powertools import Logger, Metrics

logger = Logger(service="saathride")
metrics = Metrics(namespace="SaathRide", service="saathride")

_EMAIL_RE = re.compile(r"([a-zA-Z0-9_.+-])[a-zA-Z0-9_.+-]*(@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)")
_JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "token",
        "access_token",
        "id_token",
        "refresh_token",
        "authorization",
        "secret",
        "jwt",
        "home_address",
        "residential_address",
    }
)


def mask_email(email: str) -> str:
    """Mask email local-part while preserving domain for auditability."""
    return _EMAIL_RE.sub(r"\1***\2", email)


def sanitize_log_payload(payload: Any) -> Any:
    """Recursively mask sensitive fields, JWTs, and precise coordinates in log payloads."""
    if isinstance(payload, dict):
        sanitized: dict[str, Any] = {}
        for k, v in payload.items():
            lower_k = k.lower()
            if lower_k in SENSITIVE_KEYS:
                sanitized[k] = "***REDACTED***"
            elif lower_k in ("email", "university_email") and isinstance(v, str):
                sanitized[k] = mask_email(v)
            elif lower_k in ("latitude", "longitude") and isinstance(v, (int, float)):
                # Coarse rounding (~1.1 km) in logs to protect exact user location privacy
                sanitized[k] = round(float(v), 2)
            else:
                sanitized[k] = sanitize_log_payload(v)
        return sanitized
    if isinstance(payload, list):
        return [sanitize_log_payload(item) for item in payload]
    if isinstance(payload, str):
        return _JWT_RE.sub("***JWT_REDACTED***", payload)
    return payload

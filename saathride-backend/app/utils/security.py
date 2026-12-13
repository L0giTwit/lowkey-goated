"""Security helpers: email domain verification, coordinate privacy rounding, ID generation."""

import hashlib
import uuid
from datetime import UTC, datetime


def utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(UTC)


def utc_now_iso() -> str:
    """Return ISO-8601 UTC timestamp string."""
    return utc_now().isoformat()


def generate_id(prefix: str) -> str:
    """Generate a prefixed collision-resistant unique identifier."""
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def is_allowed_university_email(email: str, allowed_domains: list[str]) -> bool:
    """Check whether an email address belongs to an allowed university domain."""
    if "@" not in email:
        return False
    domain = email.rsplit("@", 1)[1].strip().lower()
    return any(domain == allowed or domain.endswith(f".{allowed}") for allowed in allowed_domains)


def coarsen_coordinate(value: float, decimals: int = 3) -> float:
    """Coarsen coordinate precision (~110m at 3 decimals) for public board/post display."""
    return round(value, decimals)


def hash_payload(raw: str) -> str:
    """Deterministic SHA-256 digest for idempotency request comparison."""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

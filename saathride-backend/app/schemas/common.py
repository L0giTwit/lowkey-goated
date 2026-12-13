"""Shared API schemas for pagination, errors, and health checks."""

from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None


class PaginatedResponse[T](BaseModel):
    items: list[T]
    page: int
    limit: int
    total: int
    has_next: bool


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    storage_backend: str = "sql"
    auth_mode: str = "builtin"
    timestamp: str

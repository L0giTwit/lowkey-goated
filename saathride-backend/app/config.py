"""Application configuration using Pydantic Settings.

Supports both Render standalone hosting (PostgreSQL/SQLite + built-in JWT auth +
deterministic routing + in-process notifications) and AWS serverless deployment
(DynamoDB + Cognito + Amazon Location Service + EventBridge/SQS/SES/AppSync/Step Functions).
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: Literal["local", "test", "dev", "staging", "prod"] = "local"
    app_name: str = "SaathRide"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    campus_timezone: str = "Asia/Kolkata"

    # CORS
    cors_allow_origins: str = "http://localhost:3000,http://localhost:5173"

    # Storage Backend ("sql" for Render Postgres / SQLite, "dynamodb" for AWS DynamoDB)
    storage_backend: Literal["sql", "dynamodb"] = "sql"
    database_url: str = "sqlite:///./saathride.db"
    auto_seed_demo: bool = False

    # AWS Core (when storage_backend == "dynamodb")
    aws_region: str = "ap-south-1"
    dynamodb_table_name: str = "saathride-local"
    dynamodb_endpoint_url: str | None = None

    # Authentication & Campus Verification
    # "builtin": standalone HS256 JWT + /api/v1/auth/register & /login (Render-friendly)
    # "cognito": Amazon Cognito RS256 JWKS verification (AWS serverless)
    # "mock": local/test only
    auth_mode: Literal["builtin", "cognito", "mock"] = "builtin"
    use_mock_auth: bool = False
    jwt_secret: str = "local-dev-only-saathride-builtin-secret-change-in-prod"
    jwt_expire_minutes: int = 1440
    cognito_user_pool_id: str = ""
    cognito_app_client_id: str = ""
    cognito_issuer: str = ""
    allowed_university_domains: str = "university.edu,campus.ac.in,iitbbs.ac.in"
    require_admin_approval: bool = False
    default_university_id: str = "univ-001"
    mock_jwt_secret: str = "local-dev-only-saathride-mock-secret-do-not-use-in-prod"

    # Routing ("deterministic" for standalone/Render, "amazon_location" for AWS)
    routing_mode: Literal["deterministic", "amazon_location"] = "deterministic"
    use_mock_routing: bool = False
    location_route_calculator: str = "saathride-route-calculator"
    location_place_index: str = "saathride-place-index"

    # Matching Algorithm Configuration
    match_weight_route: float = Field(default=0.40, ge=0.0, le=1.0)
    match_weight_time: float = Field(default=0.30, ge=0.0, le=1.0)
    match_weight_pickup: float = Field(default=0.30, ge=0.0, le=1.0)
    max_route_detour_ratio: float = Field(default=1.35, ge=1.0, le=3.0)
    max_pickup_walk_minutes: int = Field(default=25, ge=1, le=120)
    max_pickup_distance_km: float = Field(default=6.0, ge=0.2, le=50.0)
    min_match_score: int = Field(default=45, ge=0, le=100)
    max_departure_window_gap_minutes: int = Field(default=120, ge=0, le=360)

    # Pickup Confirmation Policy
    pickup_confirmation_policy: Literal["UNANIMOUS", "MAJORITY"] = "UNANIMOUS"

    # Async Integrations ("inprocess" for standalone/Render, "aws" for EventBridge/SQS/SES/AppSync/SFN)
    integrations_mode: Literal["inprocess", "aws"] = "inprocess"
    use_mock_aws_integrations: bool = False
    eventbridge_scheduler_group: str = "saathride-reminders"
    eventbridge_scheduler_role_arn: str = ""
    notification_queue_url: str = ""
    report_queue_url: str = ""
    notification_lambda_arn: str = ""
    ses_sender_email: str = "noreply@saathride.example.edu"
    report_state_machine_arn: str = ""
    appsync_graphql_endpoint: str = ""
    appsync_api_id: str = ""

    # Rate Limiting
    rate_limit_requests_per_minute: int = Field(default=120, ge=1, le=10000)

    @model_validator(mode="after")
    def validate_safety_guards(self) -> "Settings":
        """Prevent mock providers outside local/test and enforce production secret/AWS checks."""
        if self.environment not in ("local", "test"):
            if self.use_mock_auth or self.auth_mode == "mock":
                raise ValueError("USE_MOCK_AUTH cannot be enabled outside local/test environments.")
            if self.use_mock_routing:
                raise ValueError("USE_MOCK_ROUTING cannot be enabled outside local/test environments.")
            if self.use_mock_aws_integrations:
                raise ValueError(
                    "USE_MOCK_AWS_INTEGRATIONS cannot be enabled outside local/test environments."
                )
            if self.auth_mode == "cognito" and (
                not self.cognito_user_pool_id or not self.cognito_app_client_id
            ):
                raise ValueError(
                    "COGNITO_USER_POOL_ID and COGNITO_APP_CLIENT_ID are required when AUTH_MODE=cognito."
                )
            if self.auth_mode == "builtin" and (
                len(self.jwt_secret) < 24
                or self.jwt_secret == "local-dev-only-saathride-builtin-secret-change-in-prod"
            ):
                raise ValueError(
                    "A strong JWT_SECRET (>=24 chars) is required when AUTH_MODE=builtin in non-local environments."
                )

        weight_sum = self.match_weight_route + self.match_weight_time + self.match_weight_pickup
        if abs(weight_sum - 1.0) > 1e-6:
            raise ValueError(f"Matching weights must sum to 1.0 (got {weight_sum:.4f}).")
        return self

    @property
    def effective_auth_mode(self) -> str:
        if self.use_mock_auth:
            return "mock"
        return self.auth_mode

    @property
    def use_deterministic_routing(self) -> bool:
        return self.use_mock_routing or self.routing_mode == "deterministic"

    @property
    def use_inprocess_integrations(self) -> bool:
        return self.use_mock_aws_integrations or self.integrations_mode == "inprocess"

    @property
    def allowed_domains_list(self) -> list[str]:
        return [d.strip().lower() for d in self.allowed_university_domains.split(",") if d.strip()]

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_allow_origins.split(",") if o.strip()]

    @property
    def resolved_cognito_issuer(self) -> str:
        if self.cognito_issuer:
            return self.cognito_issuer.rstrip("/")
        return f"https://cognito-idp.{self.aws_region}.amazonaws.com/{self.cognito_user_pool_id}"


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()

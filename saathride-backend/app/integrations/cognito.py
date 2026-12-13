"""Amazon Cognito JWT verification, user pool integration, and explicit local mock auth."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import boto3
import jwt
from jwt import PyJWKClient

from app.config import Settings, get_settings
from app.models.enums import UserRole
from app.utils.exceptions import AuthenticationError
from app.utils.logging import logger


@dataclass(frozen=True)
class AuthenticatedClaims:
    """Verified identity claims extracted from a Cognito (or local mock) JWT."""

    user_id: str
    email: str
    university_id: str
    role: UserRole
    email_verified: bool
    full_name: str


class TokenVerifier:
    """Verifies Cognito RS256 JWTs in production or explicit HS256 tokens in local/test."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._jwks_client: PyJWKClient | None = None

    def _get_jwks_client(self) -> PyJWKClient:
        if self._jwks_client is None:
            jwks_url = f"{self.settings.resolved_cognito_issuer}/.well-known/jwks.json"
            self._jwks_client = PyJWKClient(jwks_url, cache_keys=True)
        return self._jwks_client

    def verify_token(self, token: str) -> AuthenticatedClaims:
        if self.settings.use_mock_auth:
            if self.settings.environment not in ("local", "test"):
                raise AuthenticationError("Mock authentication is prohibited in this environment.")
            return self._verify_mock_token(token)
        return self._verify_cognito_token(token)

    def _verify_cognito_token(self, token: str) -> AuthenticatedClaims:
        if not self.settings.cognito_user_pool_id or not self.settings.cognito_app_client_id:
            raise AuthenticationError("Cognito configuration is missing.")
        try:
            signing_key = self._get_jwks_client().get_signing_key_from_jwt(token)
            decoded = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                issuer=self.settings.resolved_cognito_issuer,
                options={"verify_aud": False},  # Cognito access tokens carry client_id instead of aud
            )
        except jwt.PyJWTError as exc:
            logger.warning("Cognito JWT verification failed", extra={"reason": type(exc).__name__})
            raise AuthenticationError("Invalid or expired authentication token.") from exc

        token_use = decoded.get("token_use")
        if token_use not in ("id", "access"):
            raise AuthenticationError("Unsupported Cognito token_use.")

        aud_or_client = decoded.get("aud") if token_use == "id" else decoded.get("client_id")
        if aud_or_client != self.settings.cognito_app_client_id:
            raise AuthenticationError("Token client/audience mismatch.")

        return self._claims_from_payload(decoded)

    def _verify_mock_token(self, token: str) -> AuthenticatedClaims:
        try:
            decoded = jwt.decode(
                token,
                self.settings.mock_jwt_secret,
                algorithms=["HS256"],
                issuer="saathride-local-mock",
                audience="saathride-local-client",
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Invalid or expired local mock token.") from exc
        return self._claims_from_payload(decoded)

    def _claims_from_payload(self, payload: dict[str, Any]) -> AuthenticatedClaims:
        user_id = payload.get("sub")
        email = payload.get("email") or payload.get("username")
        if not user_id or not email:
            raise AuthenticationError("Token missing required subject or email claims.")

        groups = payload.get("cognito:groups") or []
        raw_role = payload.get("custom:role") or payload.get("role")
        if not raw_role:
            if "ADMIN" in groups:
                raw_role = UserRole.ADMIN.value
            elif "STAFF" in groups:
                raw_role = UserRole.STAFF.value
            else:
                raw_role = UserRole.STUDENT.value

        try:
            role = UserRole(str(raw_role).upper())
        except ValueError as exc:
            raise AuthenticationError("Invalid user role claim.") from exc

        university_id = str(
            payload.get("custom:university_id")
            or payload.get("university_id")
            or self.settings.default_university_id
        )
        email_verified = bool(payload.get("email_verified", False))
        full_name = str(payload.get("name") or payload.get("full_name") or email.split("@")[0])

        return AuthenticatedClaims(
            user_id=str(user_id),
            email=str(email).lower(),
            university_id=university_id,
            role=role,
            email_verified=email_verified,
            full_name=full_name,
        )


def create_mock_token(
    *,
    user_id: str,
    email: str,
    university_id: str,
    role: UserRole = UserRole.STUDENT,
    email_verified: bool = True,
    full_name: str = "Local Test User",
    expires_minutes: int = 120,
    settings: Settings | None = None,
) -> str:
    """Issue a local-only HS256 JWT matching Cognito claim format."""
    cfg = settings or get_settings()
    if cfg.environment not in ("local", "test") or not cfg.use_mock_auth:
        raise RuntimeError("Mock tokens may only be created when USE_MOCK_AUTH=true in local/test.")

    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "email": email,
        "name": full_name,
        "custom:university_id": university_id,
        "custom:role": role.value,
        "email_verified": email_verified,
        "cognito:groups": [role.value],
        "iss": "saathride-local-mock",
        "aud": "saathride-local-client",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    return jwt.encode(payload, cfg.mock_jwt_secret, algorithm="HS256")


class CognitoAdminClient:
    """Optional Cognito User Pool administrative operations."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = None

    @property
    def enabled(self) -> bool:
        return bool(self.settings.cognito_user_pool_id) and not self.settings.use_mock_auth

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = boto3.client("cognito-idp", region_name=self.settings.aws_region)
        return self._client

    def set_user_enabled(self, username: str, enabled: bool) -> None:
        if not self.enabled:
            return
        client = self._get_client()
        if enabled:
            client.admin_enable_user(
                UserPoolId=self.settings.cognito_user_pool_id,
                Username=username,
            )
        else:
            client.admin_disable_user(
                UserPoolId=self.settings.cognito_user_pool_id,
                Username=username,
            )

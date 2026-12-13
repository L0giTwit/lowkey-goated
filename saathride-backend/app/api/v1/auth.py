"""Standalone JWT authentication endpoints for Render/PostgreSQL hosting."""

from fastapi import APIRouter, Depends, status

from app.dependencies import ServiceContainer, get_container
from app.integrations.cognito import create_builtin_token, hash_password, verify_password
from app.models.domain import UserProfile
from app.models.enums import UserRole, VerificationStatus
from app.schemas.auth import AuthLoginRequest, AuthRegisterRequest, AuthTokenResponse
from app.schemas.users import UserResponse
from app.utils.exceptions import (
    AccountStatusError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
)
from app.utils.security import generate_id, is_allowed_university_email, utc_now_iso

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_campus_user(
    req: AuthRegisterRequest,
    container: ServiceContainer = Depends(get_container),
) -> AuthTokenResponse:
    """Register a verified university student or staff member when AUTH_MODE=builtin."""
    cfg = container.settings
    if cfg.effective_auth_mode != "builtin":
        raise AuthorizationError(
            "Direct registration is disabled when Cognito auth is active; register via Cognito."
        )

    email = str(req.university_email).strip().lower()
    if not is_allowed_university_email(email, cfg.allowed_domains_list):
        raise AuthorizationError(
            "Email domain is not on the university allowlist.",
            error_code="INVALID_UNIVERSITY_DOMAIN",
        )

    if container.user_repo.get_by_email(email) is not None:
        raise ConflictError("An account with this university email already exists.")

    role = UserRole(req.role)
    verification_status = (
        VerificationStatus.PENDING_ADMIN_APPROVAL
        if cfg.require_admin_approval
        else VerificationStatus.VERIFIED
    )
    now = utc_now_iso()
    user_id = generate_id("usr")

    profile = UserProfile(
        user_id=user_id,
        full_name=req.full_name.strip(),
        university_email=email,
        university_id=req.university_id.strip(),
        role=role,
        verification_status=verification_status,
        email_verified=True,
        admin_approved=(verification_status == VerificationStatus.VERIFIED),
        campus_affiliation=req.campus_affiliation.strip() if req.campus_affiliation else None,
        created_at=now,
        updated_at=now,
    )
    container.user_repo.save(profile)
    container.user_repo.save_credential(
        email=email,
        user_id=user_id,
        password_hash=hash_password(req.password),
    )

    token = create_builtin_token(
        user_id=profile.user_id,
        email=str(profile.university_email),
        university_id=profile.university_id,
        role=profile.role,
        email_verified=profile.email_verified,
        full_name=profile.full_name,
        settings=cfg,
    )
    return AuthTokenResponse(
        access_token=token,
        expires_in=cfg.jwt_expire_minutes * 60,
        user=UserResponse.model_validate(profile.model_dump()),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login_campus_user(
    req: AuthLoginRequest,
    container: ServiceContainer = Depends(get_container),
) -> AuthTokenResponse:
    """Authenticate a university member and return a signed JWT when AUTH_MODE=builtin."""
    cfg = container.settings
    if cfg.effective_auth_mode != "builtin":
        raise AuthorizationError(
            "Direct login is disabled when Cognito auth is active; authenticate via Cognito."
        )

    email = str(req.university_email).strip().lower()
    cred = container.user_repo.get_credential(email)
    if cred is None or not verify_password(req.password, str(cred.get("password_hash", ""))):
        raise AuthenticationError("Invalid university email or password.")

    profile = container.user_repo.get_by_id(str(cred["user_id"]))
    if profile is None:
        raise AuthenticationError("User profile not found.")
    if profile.verification_status == VerificationStatus.SUSPENDED:
        raise AccountStatusError("Account is suspended.", error_code="ACCOUNT_SUSPENDED")

    token = create_builtin_token(
        user_id=profile.user_id,
        email=str(profile.university_email),
        university_id=profile.university_id,
        role=profile.role,
        email_verified=profile.email_verified,
        full_name=profile.full_name,
        settings=cfg,
    )
    return AuthTokenResponse(
        access_token=token,
        expires_in=cfg.jwt_expire_minutes * 60,
        user=UserResponse.model_validate(profile.model_dump()),
    )

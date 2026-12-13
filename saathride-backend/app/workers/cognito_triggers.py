"""Amazon Cognito Lambda triggers for campus domain verification and user provisioning."""

from typing import Any

from app.config import get_settings
from app.integrations.dynamodb import get_table
from app.models.domain import UserProfile
from app.models.enums import UserRole, VerificationStatus
from app.repositories.user_repo import UserRepository
from app.utils.logging import logger, mask_email
from app.utils.security import is_allowed_university_email, utc_now_iso


def pre_sign_up_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Reject registrations outside the configured university email domain allowlist."""
    settings = get_settings()
    attrs = event.get("request", {}).get("userAttributes", {})
    email = str(attrs.get("email", "")).strip().lower()

    if not is_allowed_university_email(email, settings.allowed_domains_list):
        logger.warning(
            "Cognito PreSignUp rejected non-university email",
            extra={"email": mask_email(email)},
        )
        raise ValueError(
            "Registration restricted to verified university email domains."
        )

    # Never bypass email verification automatically
    event.setdefault("response", {})
    event["response"]["autoConfirmUser"] = False
    event["response"]["autoVerifyEmail"] = False
    return event


def post_confirmation_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Provision verified user profile in DynamoDB after Cognito email confirmation."""
    settings = get_settings()
    attrs = event.get("request", {}).get("userAttributes", {})
    user_id = str(attrs.get("sub") or event.get("userName", ""))
    email = str(attrs.get("email", "")).strip().lower()
    full_name = str(attrs.get("name") or email.split("@")[0])
    university_id = str(attrs.get("custom:university_id") or settings.default_university_id)
    raw_role = str(attrs.get("custom:role") or UserRole.STUDENT.value).upper()
    role = UserRole(raw_role) if raw_role in UserRole.__members__ else UserRole.STUDENT

    status = (
        VerificationStatus.PENDING_ADMIN_APPROVAL
        if settings.require_admin_approval and role != UserRole.ADMIN
        else VerificationStatus.VERIFIED
    )
    now = utc_now_iso()

    repo = UserRepository(get_table(settings))
    existing = repo.get_by_id(user_id)
    if existing is None:
        profile = UserProfile(
            user_id=user_id,
            full_name=full_name,
            university_email=email,
            university_id=university_id,
            role=role,
            verification_status=status,
            email_verified=True,
            admin_approved=(status == VerificationStatus.VERIFIED),
            created_at=now,
            updated_at=now,
        )
        repo.save(profile)
    else:
        repo.update_verification(
            user_id,
            verification_status=status,
            email_verified=True,
            admin_approved=(status == VerificationStatus.VERIFIED),
        )

    logger.info(
        "Cognito PostConfirmation provisioned campus profile",
        extra={"user_id": user_id, "university_id": university_id, "status": status.value},
    )
    return event

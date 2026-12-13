"""User profile, campus verification, and administrator moderation service."""

from app.config import Settings
from app.integrations.cognito import AuthenticatedClaims, CognitoAdminClient
from app.models.domain import UserProfile
from app.models.enums import UserRole, VerificationStatus
from app.repositories.report_repo import ReportRepository
from app.repositories.user_repo import UserRepository
from app.schemas.users import UserUpdateRequest
from app.utils.exceptions import AccountStatusError, AuthorizationError, ValidationError
from app.utils.security import is_allowed_university_email, utc_now_iso


class UserService:
    """Manages university user accounts, verification checks, and suspension."""

    def __init__(
        self,
        *,
        user_repo: UserRepository,
        report_repo: ReportRepository,
        cognito_admin: CognitoAdminClient,
        settings: Settings,
    ) -> None:
        self.user_repo = user_repo
        self.report_repo = report_repo
        self.cognito_admin = cognito_admin
        self.settings = settings

    def get_or_provision_from_claims(self, claims: AuthenticatedClaims) -> UserProfile:
        """Load user profile or provision initial record from verified Cognito claims."""
        existing = self.user_repo.get_by_id(claims.user_id)
        if existing is not None:
            # Synchronise email_verified upward if Cognito verified it since creation
            if claims.email_verified and not existing.email_verified:
                new_status = existing.verification_status
                if existing.verification_status == VerificationStatus.PENDING_EMAIL:
                    new_status = (
                        VerificationStatus.PENDING_ADMIN_APPROVAL
                        if self.settings.require_admin_approval
                        else VerificationStatus.VERIFIED
                    )
                existing = self.user_repo.update_verification(
                    existing.user_id,
                    verification_status=new_status,
                    email_verified=True,
                )
            return existing

        # Validate university email domain allowlist on first provisioning
        if not is_allowed_university_email(claims.email, self.settings.allowed_domains_list):
            raise AuthorizationError(
                "Email domain is not on the university allowlist.",
                error_code="INVALID_UNIVERSITY_DOMAIN",
            )

        if not claims.email_verified:
            status = VerificationStatus.PENDING_EMAIL
            admin_approved = False
        elif self.settings.require_admin_approval and claims.role != UserRole.ADMIN:
            status = VerificationStatus.PENDING_ADMIN_APPROVAL
            admin_approved = False
        else:
            status = VerificationStatus.VERIFIED
            admin_approved = True

        now = utc_now_iso()
        profile = UserProfile(
            user_id=claims.user_id,
            full_name=claims.full_name,
            university_email=claims.email,
            university_id=claims.university_id,
            role=claims.role,
            verification_status=status,
            email_verified=claims.email_verified,
            admin_approved=admin_approved,
            created_at=now,
            updated_at=now,
        )
        return self.user_repo.save(profile)

    @staticmethod
    def assert_active_verified(user: UserProfile) -> UserProfile:
        """Reject unverified or suspended accounts from core platform operations."""
        if user.verification_status == VerificationStatus.SUSPENDED:
            raise AccountStatusError(
                "Account is suspended.",
                error_code="ACCOUNT_SUSPENDED",
            )
        if user.verification_status != VerificationStatus.VERIFIED or not user.email_verified:
            raise AccountStatusError(
                f"Account is not verified (current status: {user.verification_status.value}).",
                error_code="ACCOUNT_UNVERIFIED",
            )
        return user

    def update_me(self, user: UserProfile, req: UserUpdateRequest) -> UserProfile:
        if req.full_name is None and req.campus_affiliation is None:
            raise ValidationError("No updatable profile fields provided.")
        return self.user_repo.update_profile(
            user.user_id,
            full_name=req.full_name.strip() if req.full_name else None,
            campus_affiliation=req.campus_affiliation.strip() if req.campus_affiliation else None,
        )

    def list_users(
        self,
        admin: UserProfile,
        *,
        role: UserRole | None = None,
        status: VerificationStatus | None = None,
    ) -> list[UserProfile]:
        if admin.role != UserRole.ADMIN:
            raise AuthorizationError("Administrator role required.")
        return self.user_repo.list_by_university(admin.university_id, role=role, status=status)

    def verify_user(
        self, admin: UserProfile, target_user_id: str, reason: str | None = None
    ) -> UserProfile:
        if admin.role != UserRole.ADMIN:
            raise AuthorizationError("Administrator role required.")
        target = self.user_repo.get_by_id(target_user_id)
        if target is None or target.university_id != admin.university_id:
            raise AuthorizationError("Target user not found in your university.")

        updated = self.user_repo.update_verification(
            target_user_id,
            verification_status=VerificationStatus.VERIFIED,
            email_verified=True,
            admin_approved=True,
        )
        self.cognito_admin.set_user_enabled(str(updated.university_email), True)
        self.report_repo.write_audit_log(
            university_id=admin.university_id,
            actor_id=admin.user_id,
            action="USER_VERIFIED",
            target_id=target_user_id,
            details={"reason": reason or "Admin verified"},
        )
        return updated

    def suspend_user(self, admin: UserProfile, target_user_id: str, reason: str) -> UserProfile:
        if admin.role != UserRole.ADMIN:
            raise AuthorizationError("Administrator role required.")
        if target_user_id == admin.user_id:
            raise ValidationError("Administrators cannot suspend themselves.")
        target = self.user_repo.get_by_id(target_user_id)
        if target is None or target.university_id != admin.university_id:
            raise AuthorizationError("Target user not found in your university.")

        updated = self.user_repo.update_verification(
            target_user_id,
            verification_status=VerificationStatus.SUSPENDED,
        )
        self.cognito_admin.set_user_enabled(str(updated.university_email), False)
        self.report_repo.write_audit_log(
            university_id=admin.university_id,
            actor_id=admin.user_id,
            action="USER_SUSPENDED",
            target_id=target_user_id,
            details={"reason": reason},
        )
        return updated

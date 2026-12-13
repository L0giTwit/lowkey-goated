"""User authentication, registration, and profile schemas."""

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import UserRole, VerificationStatus


class UserResponse(BaseModel):
    user_id: str
    full_name: str
    university_email: EmailStr
    university_id: str
    role: UserRole
    verification_status: VerificationStatus
    email_verified: bool
    admin_approved: bool
    campus_affiliation: str | None = None
    created_at: str
    updated_at: str


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    campus_affiliation: str | None = Field(default=None, max_length=100)


class UserRegisterRequest(BaseModel):
    """Used for Cognito / local mock registration validation."""

    full_name: str = Field(..., min_length=2, max_length=100)
    university_email: EmailStr
    university_id: str = Field(..., min_length=2, max_length=40)
    role: UserRole = UserRole.STUDENT
    campus_affiliation: str | None = Field(default=None, max_length=100)


class AdminVerifyUserRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


class AdminSuspendUserRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500)

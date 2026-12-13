"""Schemas for built-in Render JWT authentication (/api/v1/auth/*)."""

from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.users import UserResponse


class AuthRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    university_email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    university_id: str = Field(default="univ-001", min_length=2, max_length=40)
    role: Literal["STUDENT", "STAFF"] = "STUDENT"
    campus_affiliation: str | None = Field(default=None, max_length=100)


class AuthLoginRequest(BaseModel):
    university_email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse

"""User profile endpoints."""

from fastapi import APIRouter, Depends

from app.dependencies import (
    ServiceContainer,
    get_authenticated_user,
    get_container,
    get_verified_user,
)
from app.models.domain import UserProfile
from app.schemas.users import UserResponse, UserUpdateRequest

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
def get_my_profile(
    user: UserProfile = Depends(get_authenticated_user),
) -> UserResponse:
    """Return the authenticated user's campus profile and verification status."""
    return UserResponse.model_validate(user.model_dump())


@router.patch("/me", response_model=UserResponse)
def update_my_profile(
    req: UserUpdateRequest,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> UserResponse:
    """Update non-privileged profile fields for a verified campus user."""
    updated = container.user_service.update_me(user, req)
    return UserResponse.model_validate(updated.model_dump())

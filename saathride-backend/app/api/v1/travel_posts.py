"""Travel post management endpoints."""

from fastapi import APIRouter, Depends, Query, status

from app.dependencies import ServiceContainer, enforce_idempotency, get_container, get_verified_user
from app.models.domain import UserProfile
from app.schemas.common import PaginatedResponse
from app.schemas.travel_posts import (
    TravelPostCreateRequest,
    TravelPostResponse,
    TravelPostUpdateRequest,
)

router = APIRouter(prefix="/travel-posts", tags=["Travel Posts"])


@router.post(
    "",
    response_model=TravelPostResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_idempotency)],
)
def create_travel_post(
    req: TravelPostCreateRequest,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> TravelPostResponse:
    post = container.post_service.create_post(user, req)
    return TravelPostResponse.model_validate(post.model_dump())


@router.get("", response_model=PaginatedResponse[TravelPostResponse])
def list_my_travel_posts(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> PaginatedResponse[TravelPostResponse]:
    all_posts = container.post_service.list_my_posts(user)
    total = len(all_posts)
    start = (page - 1) * limit
    end = start + limit
    items = [TravelPostResponse.model_validate(p.model_dump()) for p in all_posts[start:end]]
    return PaginatedResponse(
        items=items,
        page=page,
        limit=limit,
        total=total,
        has_next=end < total,
    )


@router.get("/{post_id}", response_model=TravelPostResponse)
def get_travel_post(
    post_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> TravelPostResponse:
    post = container.post_service.get_post(user, post_id)
    return TravelPostResponse.model_validate(post.model_dump())


@router.patch("/{post_id}", response_model=TravelPostResponse)
def update_travel_post(
    post_id: str,
    req: TravelPostUpdateRequest,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> TravelPostResponse:
    post = container.post_service.update_post(user, post_id, req)
    return TravelPostResponse.model_validate(post.model_dump())


@router.delete("/{post_id}", response_model=TravelPostResponse)
def cancel_travel_post(
    post_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> TravelPostResponse:
    post = container.post_service.cancel_post(user, post_id)
    return TravelPostResponse.model_validate(post.model_dump())

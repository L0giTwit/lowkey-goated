"""Intelligent route-matching endpoints."""

from fastapi import APIRouter, Depends, Query

from app.dependencies import ServiceContainer, get_container, get_verified_user
from app.models.domain import UserProfile
from app.schemas.matching import MatchSearchRequest, MatchSearchResponse

router = APIRouter(tags=["Route Matching"])


@router.post("/matches/search", response_model=MatchSearchResponse)
def search_matches(
    req: MatchSearchRequest,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> MatchSearchResponse:
    return container.matching_service.search_from_request(user, req)


@router.get("/travel-posts/{post_id}/matches", response_model=MatchSearchResponse)
def get_matches_for_post(
    post_id: str,
    max_results: int = Query(default=15, ge=1, le=50),
    min_score: int | None = Query(default=None, ge=0, le=100),
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> MatchSearchResponse:
    return container.matching_service.match_for_post(
        user=user,
        post_id=post_id,
        max_results=max_results,
        min_score=min_score,
    )

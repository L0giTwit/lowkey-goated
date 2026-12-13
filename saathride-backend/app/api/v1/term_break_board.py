"""Term-Break Travel Board endpoints."""

from fastapi import APIRouter, Depends, Query

from app.dependencies import ServiceContainer, get_container, get_verified_user
from app.models.domain import UserProfile
from app.models.enums import DestinationType
from app.schemas.board import TermBreakBoardResponse

router = APIRouter(prefix="/term-break-board", tags=["Term-Break Travel Board"])


@router.get("", response_model=TermBreakBoardResponse)
def get_term_break_board(
    destination: str | None = Query(default=None),
    destination_type: DestinationType | None = Query(default=None),
    departure_date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    departure_window: str | None = Query(default=None),
    university_id: str | None = Query(default=None),
    compatible_with_post_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> TermBreakBoardResponse:
    return container.board_service.get_board(
        user=user,
        departure_date=departure_date,
        destination_type=destination_type,
        destination=destination,
        departure_window=departure_window,
        university_id=university_id,
        compatible_with_post_id=compatible_with_post_id,
        page=page,
        limit=limit,
    )

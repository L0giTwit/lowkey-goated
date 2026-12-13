"""Pickup locations and pickup confirmation workflow endpoints."""

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from app.dependencies import ServiceContainer, enforce_idempotency, get_container, get_verified_user
from app.models.domain import UserProfile
from app.schemas.groups import GroupResponse
from app.schemas.pickups import (
    ApprovedPickupPointResponse,
    ConfirmPickupRequest,
    PickupProposalCreateRequest,
    PickupProposalResponse,
    PickupProposalVoteRequest,
)
from app.schemas.trips import TripResponse

router = APIRouter(tags=["Pickup Points"])


class ConfirmPickupResponse(BaseModel):
    group: GroupResponse
    trip: TripResponse


@router.get("/pickup-points", response_model=list[ApprovedPickupPointResponse])
def list_approved_pickup_points(
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> list[ApprovedPickupPointResponse]:
    points = container.pickup_service.list_approved_points(user)
    return [ApprovedPickupPointResponse.model_validate(p.model_dump()) for p in points]


@router.post(
    "/groups/{group_id}/pickup-proposals",
    response_model=PickupProposalResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_idempotency)],
)
def create_pickup_proposal(
    group_id: str,
    req: PickupProposalCreateRequest,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> PickupProposalResponse:
    proposal = container.pickup_service.propose_pickup(user, group_id, req)
    return PickupProposalResponse.model_validate(proposal.model_dump())


@router.get("/groups/{group_id}/pickup-proposals", response_model=list[PickupProposalResponse])
def list_pickup_proposals(
    group_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> list[PickupProposalResponse]:
    proposals = container.pickup_service.list_proposals(user, group_id)
    return [PickupProposalResponse.model_validate(p.model_dump()) for p in proposals]


@router.post(
    "/groups/{group_id}/pickup-proposals/{proposal_id}/vote",
    response_model=PickupProposalResponse,
)
def vote_pickup_proposal(
    group_id: str,
    proposal_id: str,
    req: PickupProposalVoteRequest,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> PickupProposalResponse:
    proposal = container.pickup_service.vote_on_proposal(user, group_id, proposal_id, req)
    return PickupProposalResponse.model_validate(proposal.model_dump())


@router.post("/groups/{group_id}/confirm-pickup", response_model=ConfirmPickupResponse)
def confirm_group_pickup(
    group_id: str,
    req: ConfirmPickupRequest | None = None,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> ConfirmPickupResponse:
    group, trip = container.pickup_service.confirm_pickup(
        user,
        group_id,
        proposal_id=req.proposal_id if req else None,
    )
    return ConfirmPickupResponse(
        group=GroupResponse.model_validate(group.model_dump()),
        trip=TripResponse.model_validate(trip.model_dump()),
    )

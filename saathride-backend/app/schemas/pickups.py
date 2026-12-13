"""Pickup location and pickup proposal confirmation schemas."""

from pydantic import BaseModel, Field

from app.models.domain import Coordinates
from app.models.enums import FinalConfirmationStatus, PickupApprovalStatus, PickupCategory


class ApprovedPickupPointResponse(BaseModel):
    point_id: str
    university_id: str
    name: str
    approximate_address: str
    coordinates: Coordinates
    category: PickupCategory
    is_active: bool


class AdminPickupPointCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    approximate_address: str = Field(..., min_length=4, max_length=200)
    coordinates: Coordinates
    category: PickupCategory
    university_id: str | None = None


class AdminPickupPointUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    approximate_address: str | None = Field(default=None, min_length=4, max_length=200)
    coordinates: Coordinates | None = None
    category: PickupCategory | None = None
    is_active: bool | None = None


class PickupProposalCreateRequest(BaseModel):
    pickup_point_id: str | None = None
    location_name: str | None = Field(default=None, min_length=2, max_length=120)
    approximate_address: str | None = Field(default=None, min_length=4, max_length=200)
    coordinates: Coordinates | None = None


class PickupProposalVoteRequest(BaseModel):
    vote: str = Field(..., pattern="^(APPROVE|REJECT)$")
    reason: str | None = Field(default=None, max_length=250)


class ConfirmPickupRequest(BaseModel):
    proposal_id: str | None = None


class PickupProposalResponse(BaseModel):
    pickup_proposal_id: str
    group_id: str
    proposer_id: str
    pickup_point_id: str | None = None
    location_name: str
    approximate_address: str
    coordinates: Coordinates
    approval_status: PickupApprovalStatus
    approvals: list[str]
    rejections: list[str]
    final_confirmation_status: FinalConfirmationStatus
    created_at: str
    updated_at: str

"""Shared ride group and join request schemas."""

from pydantic import BaseModel, Field

from app.models.domain import Coordinates, DepartureWindow, PickupPointSummary
from app.models.enums import DestinationType, GroupStatus, JoinRequestStatus


class GroupCreateRequest(BaseModel):
    post_id: str
    preferred_group_size: int = Field(default=4, ge=2, le=6)
    proposed_pickup_point_ids: list[str] = Field(default_factory=list)


class GroupJoinRequestCreate(BaseModel):
    post_id: str | None = None
    message: str | None = Field(default=None, max_length=300)


class GroupMemberInfo(BaseModel):
    user_id: str
    full_name: str
    role: str  # ORGANISER or MEMBER
    campus_affiliation: str | None = None
    joined_at: str


class GroupResponse(BaseModel):
    group_id: str
    university_id: str
    organiser_id: str
    destination_id: str
    destination_name: str
    destination_type: DestinationType
    destination_coordinates: Coordinates | None = None
    departure_date: str
    departure_window: DepartureWindow
    member_ids: list[str]
    member_count: int
    preferred_group_size: int
    proposed_pickup_points: list[PickupPointSummary]
    confirmed_pickup_point: PickupPointSummary | None = None
    group_status: GroupStatus
    created_at: str
    updated_at: str


class JoinRequestResponse(BaseModel):
    request_id: str
    group_id: str
    university_id: str
    requester_id: str
    post_id: str | None = None
    message: str | None = None
    status: JoinRequestStatus
    created_at: str
    updated_at: str

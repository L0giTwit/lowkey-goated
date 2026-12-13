"""Core Pydantic v2 domain models representing SaathRide entities."""

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import (
    DestinationType,
    FinalConfirmationStatus,
    GroupStatus,
    JoinRequestStatus,
    PickupApprovalStatus,
    PickupCategory,
    PostStatus,
    ReportCategory,
    ReportStatus,
    TripStatus,
    UserRole,
    VerificationStatus,
)


class Coordinates(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class DepartureWindow(BaseModel):
    start: str = Field(..., pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end: str = Field(..., pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class UserProfile(BaseModel):
    user_id: str
    full_name: str
    university_email: EmailStr
    university_id: str
    role: UserRole
    verification_status: VerificationStatus
    email_verified: bool = False
    admin_approved: bool = False
    campus_affiliation: str | None = None
    created_at: str
    updated_at: str


class TravelPost(BaseModel):
    post_id: str
    creator_id: str
    university_id: str
    origin_area: str
    origin_coordinates: Coordinates
    destination_type: DestinationType
    destination_name: str
    destination_id: str
    destination_coordinates: Coordinates
    departure_date: str
    departure_window_start: str
    departure_window_end: str
    approximate_number_of_travellers: int = Field(default=1, ge=1, le=6)
    preferred_pickup_area: str
    optional_notes: str | None = None
    post_status: PostStatus
    active_group_id: str | None = None
    created_at: str
    updated_at: str


class PickupPointSummary(BaseModel):
    point_id: str | None = None
    name: str
    approximate_address: str
    coordinates: Coordinates


class RideGroup(BaseModel):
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
    preferred_group_size: int = Field(default=4, ge=2, le=6)
    proposed_pickup_points: list[PickupPointSummary] = Field(default_factory=list)
    confirmed_pickup_point: PickupPointSummary | None = None
    group_status: GroupStatus
    created_at: str
    updated_at: str


class GroupMembership(BaseModel):
    group_id: str
    user_id: str
    university_id: str
    post_id: str | None = None
    role: str = "MEMBER"  # ORGANISER or MEMBER
    joined_at: str


class JoinRequest(BaseModel):
    request_id: str
    group_id: str
    university_id: str
    requester_id: str
    post_id: str | None = None
    message: str | None = None
    status: JoinRequestStatus
    created_at: str
    updated_at: str


class ApprovedPickupPoint(BaseModel):
    point_id: str
    university_id: str
    name: str
    approximate_address: str
    coordinates: Coordinates
    category: PickupCategory
    is_active: bool = True
    created_by: str
    created_at: str
    updated_at: str


class PickupProposal(BaseModel):
    pickup_proposal_id: str
    group_id: str
    university_id: str
    proposer_id: str
    pickup_point_id: str | None = None
    location_name: str
    approximate_address: str
    coordinates: Coordinates
    approval_status: PickupApprovalStatus
    approvals: list[str] = Field(default_factory=list)
    rejections: list[str] = Field(default_factory=list)
    final_confirmation_status: FinalConfirmationStatus
    version: int = 1
    created_at: str
    updated_at: str


class TripDestination(BaseModel):
    destination_id: str
    destination_name: str
    destination_type: DestinationType


class TripConfirmationState(BaseModel):
    confirmed_by: list[str] = Field(default_factory=list)
    confirmed_at: str | None = None


class TripRecord(BaseModel):
    trip_id: str
    group_id: str
    university_id: str
    participant_ids: list[str]
    destination: TripDestination
    confirmed_pickup_point: PickupPointSummary
    scheduled_departure: str
    departure_confirmation: TripConfirmationState = Field(default_factory=TripConfirmationState)
    completion_confirmation: TripConfirmationState = Field(default_factory=TripConfirmationState)
    trip_status: TripStatus
    created_at: str
    completed_at: str | None = None
    updated_at: str


class ReportRecord(BaseModel):
    report_id: str
    university_id: str
    reporter_id: str
    reported_user_id: str | None = None
    group_id: str | None = None
    trip_id: str | None = None
    post_id: str | None = None
    category: ReportCategory
    description: str
    report_status: ReportStatus
    submitted_at: str
    updated_at: str
    admin_notes: str | None = None
    resolution_summary: str | None = None
    reviewed_by: str | None = None
    task_token: str | None = None


class NotificationOutboxRecord(BaseModel):
    notification_id: str
    university_id: str
    group_id: str | None = None
    recipient_user_ids: list[str]
    event_type: str
    subject: str
    body: str
    status: str  # PENDING, SENT, FAILED
    channel: str = "EMAIL"
    scheduled_for: str | None = None
    created_at: str
    updated_at: str

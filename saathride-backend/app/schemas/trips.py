"""Digital trip record schemas."""

from pydantic import BaseModel, Field

from app.models.domain import PickupPointSummary, TripConfirmationState, TripDestination
from app.models.enums import TripStatus


class TripCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


class TripResponse(BaseModel):
    trip_id: str
    group_id: str
    university_id: str
    participant_ids: list[str]
    destination: TripDestination
    confirmed_pickup_point: PickupPointSummary
    scheduled_departure: str
    departure_confirmation: TripConfirmationState
    completion_confirmation: TripConfirmationState
    trip_status: TripStatus
    created_at: str
    completed_at: str | None = None
    updated_at: str

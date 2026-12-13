"""Travel post request and response schemas."""

from datetime import date

from pydantic import BaseModel, Field, model_validator

from app.models.domain import Coordinates
from app.models.enums import DestinationType, PostStatus


class TravelPostCreateRequest(BaseModel):
    origin_area: str = Field(..., min_length=2, max_length=120)
    origin_coordinates: Coordinates
    destination_type: DestinationType
    destination_name: str = Field(..., min_length=2, max_length=120)
    destination_id: str = Field(..., min_length=2, max_length=80)
    destination_coordinates: Coordinates
    departure_date: date
    departure_window_start: str = Field(..., pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    departure_window_end: str = Field(..., pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    approximate_number_of_travellers: int = Field(default=1, ge=1, le=6)
    preferred_pickup_area: str = Field(..., min_length=2, max_length=120)
    optional_notes: str | None = Field(default=None, max_length=500)
    publish_immediately: bool = True

    @model_validator(mode="after")
    def validate_times_and_date(self) -> "TravelPostCreateRequest":
        if self.departure_window_end <= self.departure_window_start:
            raise ValueError("departure_window_end must be strictly after departure_window_start.")
        return self


class TravelPostUpdateRequest(BaseModel):
    origin_area: str | None = Field(default=None, min_length=2, max_length=120)
    origin_coordinates: Coordinates | None = None
    destination_type: DestinationType | None = None
    destination_name: str | None = Field(default=None, min_length=2, max_length=120)
    destination_id: str | None = Field(default=None, min_length=2, max_length=80)
    destination_coordinates: Coordinates | None = None
    departure_date: date | None = None
    departure_window_start: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    departure_window_end: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    approximate_number_of_travellers: int | None = Field(default=None, ge=1, le=6)
    preferred_pickup_area: str | None = Field(default=None, min_length=2, max_length=120)
    optional_notes: str | None = Field(default=None, max_length=500)
    post_status: PostStatus | None = None


class TravelPostResponse(BaseModel):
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
    approximate_number_of_travellers: int
    preferred_pickup_area: str
    optional_notes: str | None = None
    post_status: PostStatus
    active_group_id: str | None = None
    created_at: str
    updated_at: str


class PublicTravelPostSummary(BaseModel):
    """Privacy-safe travel post representation for term-break board and discovery."""

    post_id: str
    university_id: str
    origin_area: str
    approximate_origin_coordinates: Coordinates
    destination_type: DestinationType
    destination_name: str
    destination_id: str
    departure_date: str
    departure_window_start: str
    departure_window_end: str
    approximate_number_of_travellers: int
    preferred_pickup_area: str
    post_status: PostStatus
    active_group_id: str | None = None

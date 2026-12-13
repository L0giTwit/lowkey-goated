"""Intelligent route-matching request and response schemas."""

from pydantic import BaseModel, Field

from app.models.domain import Coordinates, DepartureWindow
from app.models.enums import DestinationType


class MatchSearchRequest(BaseModel):
    post_id: str | None = None
    origin_area: str | None = Field(default=None, min_length=2, max_length=120)
    origin_coordinates: Coordinates | None = None
    destination_type: DestinationType | None = None
    destination_id: str | None = None
    destination_name: str | None = None
    destination_coordinates: Coordinates | None = None
    departure_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    departure_window_start: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    departure_window_end: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    max_results: int = Field(default=15, ge=1, le=50)
    min_score: int | None = Field(default=None, ge=0, le=100)


class SuggestedPickupPointInfo(BaseModel):
    point_id: str
    name: str
    approximate_address: str
    latitude: float
    longitude: float
    estimated_walk_minutes_requester: float
    estimated_walk_minutes_candidate: float
    estimated_distance_km_requester: float
    estimated_distance_km_candidate: float
    accessibility_score: float


class ScoreBreakdown(BaseModel):
    route_compatibility_score: float
    departure_window_score: float
    pickup_accessibility_score: float
    route_similarity_method: str  # MEASURED_GEOMETRY_CORRIDOR or HEURISTIC_FALLBACK
    route_corridor_overlap_ratio: float | None = None
    detour_ratio: float | None = None
    time_overlap_minutes: int


class MatchCandidateResponse(BaseModel):
    post_id: str
    university_id: str
    origin_area: str
    match_score: int = Field(..., ge=0, le=100)
    destination: str
    destination_id: str
    destination_type: DestinationType
    departure_date: str
    departure_window: DepartureWindow
    approximate_number_of_travellers: int
    suggested_pickup_point: SuggestedPickupPointInfo | None = None
    alternative_pickup_points: list[SuggestedPickupPointInfo] = Field(default_factory=list)
    score_breakdown: ScoreBreakdown
    match_reasons: list[str]
    active_group_id: str | None = None


class MatchSearchResponse(BaseModel):
    query_post_id: str | None = None
    total_candidates_evaluated: int
    matches: list[MatchCandidateResponse]

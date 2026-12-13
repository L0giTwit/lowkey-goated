"""Term-break travel board schemas."""

from pydantic import BaseModel

from app.models.enums import DestinationType, TimeBucket
from app.schemas.travel_posts import PublicTravelPostSummary


class BoardWindowSlot(BaseModel):
    start: str
    end: str
    post_count: int
    posts: list[PublicTravelPostSummary]


class BoardTimeBucketGroup(BaseModel):
    bucket: TimeBucket
    label: str
    slots: list[BoardWindowSlot]


class BoardDestinationGroup(BaseModel):
    destination_id: str
    destination_name: str
    destination_type: DestinationType
    departure_date: str
    total_posts: int
    time_buckets: list[BoardTimeBucketGroup]


class TermBreakBoardResponse(BaseModel):
    university_id: str
    page: int
    limit: int
    total_posts: int
    has_next: bool
    groups: list[BoardDestinationGroup]

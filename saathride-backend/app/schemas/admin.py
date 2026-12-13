"""Administrator dashboard schemas."""

from pydantic import BaseModel


class AdminDashboardResponse(BaseModel):
    university_id: str
    total_users: int
    pending_verifications: int
    suspended_users: int
    active_travel_posts: int
    active_groups: int
    confirmed_trips: int
    open_reports: int
    under_review_reports: int
    approved_pickup_points: int

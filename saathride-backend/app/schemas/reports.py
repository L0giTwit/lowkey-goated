"""Safety and misconduct reporting schemas."""

from pydantic import BaseModel, Field

from app.models.enums import ReportCategory, ReportStatus


class ReportCreateRequest(BaseModel):
    reported_user_id: str | None = None
    group_id: str | None = None
    trip_id: str | None = None
    post_id: str | None = None
    category: ReportCategory
    description: str = Field(..., min_length=10, max_length=2000)


class ReportReporterResponse(BaseModel):
    """Report view returned to the reporter (never exposes internal admin notes)."""

    report_id: str
    category: ReportCategory
    description: str
    report_status: ReportStatus
    submitted_at: str
    updated_at: str
    resolution_summary: str | None = None


class AdminReportResponse(BaseModel):
    """Full report view for authorised administrators only."""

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


class AdminReportUpdateRequest(BaseModel):
    report_status: ReportStatus
    admin_notes: str | None = Field(default=None, max_length=2000)
    resolution_summary: str | None = Field(default=None, max_length=1000)

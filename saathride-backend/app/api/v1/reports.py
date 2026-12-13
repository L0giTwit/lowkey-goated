"""Safety and misconduct reporting endpoints."""

from fastapi import APIRouter, Depends, status

from app.dependencies import ServiceContainer, enforce_idempotency, get_container, get_verified_user
from app.models.domain import UserProfile
from app.schemas.reports import ReportCreateRequest, ReportReporterResponse

router = APIRouter(prefix="/reports", tags=["Reporting & Safety"])


@router.post(
    "",
    response_model=ReportReporterResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_idempotency)],
)
def submit_report(
    req: ReportCreateRequest,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> ReportReporterResponse:
    report = container.report_service.submit_report(user, req)
    return ReportReporterResponse.model_validate(report.model_dump())


@router.get("/my", response_model=list[ReportReporterResponse])
def list_my_reports(
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> list[ReportReporterResponse]:
    reports = container.report_service.list_my_reports(user)
    return [ReportReporterResponse.model_validate(r.model_dump()) for r in reports]

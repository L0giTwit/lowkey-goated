"""Administrator moderation, verification, reporting, and pickup point endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, Query, status

from app.dependencies import ServiceContainer, get_admin_user, get_container
from app.models.domain import UserProfile
from app.models.enums import (
    DestinationType,
    GroupStatus,
    PostStatus,
    ReportStatus,
    TripStatus,
    UserRole,
    VerificationStatus,
)
from app.schemas.admin import AdminDashboardResponse
from app.schemas.pickups import (
    AdminPickupPointCreateRequest,
    AdminPickupPointUpdateRequest,
    ApprovedPickupPointResponse,
)
from app.schemas.reports import AdminReportResponse, AdminReportUpdateRequest
from app.schemas.users import AdminSuspendUserRequest, AdminVerifyUserRequest, UserResponse

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/dashboard", response_model=AdminDashboardResponse)
def get_admin_dashboard(
    admin: UserProfile = Depends(get_admin_user),
    container: ServiceContainer = Depends(get_container),
) -> AdminDashboardResponse:
    univ = admin.university_id
    users = container.user_repo.list_by_university(univ)
    today = date.today().isoformat()
    posts_today = container.post_repo.query_board_posts(
        university_id=univ,
        destination_type=DestinationType.RAILWAY_STATION,
        departure_date=today,
    ) + container.post_repo.query_board_posts(
        university_id=univ,
        destination_type=DestinationType.AIRPORT,
        departure_date=today,
    )
    groups = container.group_repo.list_university_groups(univ)
    trips = container.trip_repo.list_university_trips(univ)
    open_reports = container.report_repo.list_for_admin(
        university_id=univ, status=ReportStatus.OPEN
    )
    review_reports = container.report_repo.list_for_admin(
        university_id=univ, status=ReportStatus.UNDER_REVIEW
    )
    pickups = container.pickup_repo.list_approved_points(univ, active_only=True)

    return AdminDashboardResponse(
        university_id=univ,
        total_users=len(users),
        pending_verifications=sum(
            1
            for u in users
            if u.verification_status
            in (VerificationStatus.PENDING_EMAIL, VerificationStatus.PENDING_ADMIN_APPROVAL)
        ),
        suspended_users=sum(
            1 for u in users if u.verification_status == VerificationStatus.SUSPENDED
        ),
        active_travel_posts=sum(
            1 for p in posts_today if p.post_status in (PostStatus.PUBLISHED, PostStatus.GROUPED)
        ),
        active_groups=sum(
            1
            for g in groups
            if g.group_status
            in (
                GroupStatus.FORMING,
                GroupStatus.AWAITING_PICKUP_CONFIRMATION,
                GroupStatus.CONFIRMED,
            )
        ),
        confirmed_trips=sum(1 for t in trips if t.trip_status == TripStatus.CONFIRMED),
        open_reports=len(open_reports),
        under_review_reports=len(review_reports),
        approved_pickup_points=len(pickups),
    )


@router.get("/users", response_model=list[UserResponse])
def list_university_users(
    role: UserRole | None = Query(default=None),
    verification_status: VerificationStatus | None = Query(default=None),
    admin: UserProfile = Depends(get_admin_user),
    container: ServiceContainer = Depends(get_container),
) -> list[UserResponse]:
    users = container.user_service.list_users(admin, role=role, status=verification_status)
    return [UserResponse.model_validate(u.model_dump()) for u in users]


@router.post("/users/{user_id}/verify", response_model=UserResponse)
def verify_user(
    user_id: str,
    req: AdminVerifyUserRequest | None = None,
    admin: UserProfile = Depends(get_admin_user),
    container: ServiceContainer = Depends(get_container),
) -> UserResponse:
    user = container.user_service.verify_user(
        admin, user_id, reason=req.reason if req else None
    )
    return UserResponse.model_validate(user.model_dump())


@router.post("/users/{user_id}/suspend", response_model=UserResponse)
def suspend_user(
    user_id: str,
    req: AdminSuspendUserRequest,
    admin: UserProfile = Depends(get_admin_user),
    container: ServiceContainer = Depends(get_container),
) -> UserResponse:
    user = container.user_service.suspend_user(admin, user_id, reason=req.reason)
    return UserResponse.model_validate(user.model_dump())


@router.get("/reports", response_model=list[AdminReportResponse])
def list_admin_reports(
    report_status: ReportStatus | None = Query(default=None),
    admin: UserProfile = Depends(get_admin_user),
    container: ServiceContainer = Depends(get_container),
) -> list[AdminReportResponse]:
    reports = container.report_service.list_admin_reports(admin, status=report_status)
    return [AdminReportResponse.model_validate(r.model_dump()) for r in reports]


@router.get("/reports/{report_id}", response_model=AdminReportResponse)
def get_admin_report(
    report_id: str,
    admin: UserProfile = Depends(get_admin_user),
    container: ServiceContainer = Depends(get_container),
) -> AdminReportResponse:
    report = container.report_service.get_admin_report(admin, report_id)
    return AdminReportResponse.model_validate(report.model_dump())


@router.patch("/reports/{report_id}", response_model=AdminReportResponse)
def update_admin_report(
    report_id: str,
    req: AdminReportUpdateRequest,
    admin: UserProfile = Depends(get_admin_user),
    container: ServiceContainer = Depends(get_container),
) -> AdminReportResponse:
    report = container.report_service.update_admin_report(admin, report_id, req)
    return AdminReportResponse.model_validate(report.model_dump())


@router.post(
    "/pickup-points",
    response_model=ApprovedPickupPointResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_approved_pickup_point(
    req: AdminPickupPointCreateRequest,
    admin: UserProfile = Depends(get_admin_user),
    container: ServiceContainer = Depends(get_container),
) -> ApprovedPickupPointResponse:
    point = container.pickup_service.create_approved_point(admin, req)
    return ApprovedPickupPointResponse.model_validate(point.model_dump())


@router.patch("/pickup-points/{point_id}", response_model=ApprovedPickupPointResponse)
def update_approved_pickup_point(
    point_id: str,
    req: AdminPickupPointUpdateRequest,
    admin: UserProfile = Depends(get_admin_user),
    container: ServiceContainer = Depends(get_container),
) -> ApprovedPickupPointResponse:
    point = container.pickup_service.update_approved_point(admin, point_id, req)
    return ApprovedPickupPointResponse.model_validate(point.model_dump())

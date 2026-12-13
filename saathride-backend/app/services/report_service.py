"""Safety and misconduct reporting service with strict privacy and Step Functions orchestration."""

from app.integrations.sqs import SQSClient
from app.integrations.stepfunctions import StepFunctionsClient
from app.models.domain import ReportRecord, UserProfile
from app.models.enums import ReportStatus, UserRole
from app.repositories.report_repo import ReportRepository
from app.schemas.reports import AdminReportUpdateRequest, ReportCreateRequest
from app.services.notification_service import NotificationService
from app.utils.exceptions import AuthorizationError, ValidationError
from app.utils.security import generate_id, utc_now_iso


class ReportService:
    """Manages safety report submission, acknowledgement, and admin review lifecycle.

    Reports are NEVER broadcast to AppSync board or group subscriptions and never
    auto-penalise or auto-accuse a user.
    """

    def __init__(
        self,
        *,
        report_repo: ReportRepository,
        notification_service: NotificationService,
        sqs_client: SQSClient,
        sfn_client: StepFunctionsClient,
    ) -> None:
        self.report_repo = report_repo
        self.notification_service = notification_service
        self.sqs_client = sqs_client
        self.sfn_client = sfn_client

    def submit_report(self, user: UserProfile, req: ReportCreateRequest) -> ReportRecord:
        if req.reported_user_id and req.reported_user_id == user.user_id:
            raise ValidationError("You cannot file a report against yourself.")

        now = utc_now_iso()
        report = ReportRecord(
            report_id=generate_id("rep"),
            university_id=user.university_id,
            reporter_id=user.user_id,
            reported_user_id=req.reported_user_id,
            group_id=req.group_id,
            trip_id=req.trip_id,
            post_id=req.post_id,
            category=req.category,
            description=req.description.strip(),
            report_status=ReportStatus.OPEN,
            submitted_at=now,
            updated_at=now,
        )
        self.report_repo.create(report)

        # Enqueue report processing event & start Step Functions review workflow
        self.sqs_client.send_report_event(
            {
                "event_type": "REPORT_SUBMITTED",
                "report_id": report.report_id,
                "university_id": report.university_id,
                "category": report.category.value,
                "idempotency_key": f"report-submit:{report.report_id}",
            }
        )
        self.sfn_client.start_report_workflow(
            report_id=report.report_id,
            university_id=report.university_id,
            category=report.category.value,
        )

        # Send private acknowledgement email to reporter only
        self.notification_service.emit_email_notification(
            university_id=user.university_id,
            recipient_user_ids=[user.user_id],
            event_type="REPORT_ACKNOWLEDGEMENT",
            subject=f"SaathRide: Safety report {report.report_id} received",
            body=(
                f"Your safety report ({report.report_id}) under category {report.category.value} "
                "has been received and queued for confidential administrative review."
            ),
        )
        return report

    def list_my_reports(self, user: UserProfile) -> list[ReportRecord]:
        return self.report_repo.list_by_reporter(user.user_id)

    def list_admin_reports(
        self,
        admin: UserProfile,
        *,
        status: ReportStatus | None = None,
        university_id: str | None = None,
    ) -> list[ReportRecord]:
        if admin.role != UserRole.ADMIN:
            raise AuthorizationError("Only authorised administrators can view all reports.")
        target_univ = university_id or admin.university_id
        return self.report_repo.list_for_admin(university_id=target_univ, status=status)

    def get_admin_report(self, admin: UserProfile, report_id: str) -> ReportRecord:
        if admin.role != UserRole.ADMIN:
            raise AuthorizationError("Only authorised administrators can view full report details.")
        report = self.report_repo.require_by_id(report_id)
        if report.university_id != admin.university_id:
            raise AuthorizationError("Cannot access reports from another university.")
        return report

    def update_admin_report(
        self,
        admin: UserProfile,
        report_id: str,
        req: AdminReportUpdateRequest,
    ) -> ReportRecord:
        if admin.role != UserRole.ADMIN:
            raise AuthorizationError("Only authorised administrators can update report status.")
        report = self.report_repo.require_by_id(report_id)
        if report.university_id != admin.university_id:
            raise AuthorizationError("Cannot manage reports from another university.")

        now = utc_now_iso()
        updates = {
            "report_status": req.report_status,
            "updated_at": now,
            "reviewed_by": admin.user_id,
        }
        if req.admin_notes is not None:
            updates["admin_notes"] = req.admin_notes
        if req.resolution_summary is not None:
            updates["resolution_summary"] = req.resolution_summary

        updated = report.model_copy(update=updates)
        self.report_repo.save(updated)

        if report.task_token and req.report_status in (
            ReportStatus.RESOLVED,
            ReportStatus.DISMISSED,
        ):
            self.sfn_client.send_task_success(
                task_token=report.task_token,
                output={
                    "report_id": report.report_id,
                    "final_status": req.report_status.value,
                    "reviewed_by": admin.user_id,
                    "resolution_summary": req.resolution_summary,
                },
            )

        self.report_repo.write_audit_log(
            university_id=admin.university_id,
            actor_id=admin.user_id,
            action="REPORT_STATUS_UPDATED",
            target_id=report.report_id,
            details={
                "previous_status": report.report_status.value,
                "new_status": req.report_status.value,
            },
        )
        return updated

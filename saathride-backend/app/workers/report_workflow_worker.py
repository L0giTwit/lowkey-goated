"""AWS Step Functions task handlers for the safety report review workflow."""

from typing import Any

from app.config import Settings, get_settings
from app.integrations.dynamodb import get_table
from app.integrations.ses import SESClient
from app.models.enums import ReportStatus, UserRole
from app.repositories.report_repo import ReportRepository
from app.repositories.user_repo import UserRepository
from app.utils.logging import logger
from app.utils.security import utc_now_iso


def execute_report_step(
    event: dict[str, Any],
    *,
    settings: Settings | None = None,
    table: Any = None,
    ses_client: SESClient | None = None,
) -> dict[str, Any]:
    """Execute one stage of the Step Functions report-handling state machine."""
    cfg = settings or get_settings()
    ddb_table = table if table is not None else get_table(cfg)
    report_repo = ReportRepository(ddb_table)
    user_repo = UserRepository(ddb_table)
    ses = ses_client or SESClient(cfg)

    action = str(event.get("action", ""))
    report_id = str(event["report_id"])
    report = report_repo.require_by_id(report_id)
    now = utc_now_iso()

    if action == "ACKNOWLEDGE_REPORTER":
        if report.report_status == ReportStatus.OPEN:
            updated = report.model_copy(
                update={"report_status": ReportStatus.ACKNOWLEDGED, "updated_at": now}
            )
            report_repo.save(updated)
        reporter = user_repo.get_by_id(report.reporter_id)
        if reporter:
            ses.send_email(
                to_addresses=[str(reporter.university_email)],
                subject=f"SaathRide: Report {report.report_id} acknowledged",
                body_text=(
                    f"Your safety report ({report.report_id}) has been acknowledged and assigned "
                    "for campus administrative review."
                ),
            )
        return {"report_id": report_id, "report_status": ReportStatus.ACKNOWLEDGED.value}

    if action == "NOTIFY_ADMIN":
        admins = user_repo.list_by_university(report.university_id, role=UserRole.ADMIN)
        admin_emails = [str(a.university_email) for a in admins]
        if admin_emails:
            ses.send_email(
                to_addresses=admin_emails,
                subject=f"SaathRide Admin Alert: Safety report {report.report_id} requires review",
                body_text=(
                    f"Report ID: {report.report_id}\nCategory: {report.category.value}\n"
                    f"University: {report.university_id}\n"
                    "Please sign in to the SaathRide Admin Portal to review."
                ),
            )
        updated = report.model_copy(
            update={
                "report_status": ReportStatus.UNDER_REVIEW,
                "task_token": event.get("task_token") or report.task_token,
                "updated_at": now,
            }
        )
        report_repo.save(updated)
        return {"report_id": report_id, "report_status": ReportStatus.UNDER_REVIEW.value}

    if action == "CLOSE_WORKFLOW":
        final_status_raw = str(event.get("final_status", ReportStatus.RESOLVED.value))
        final_status = ReportStatus(final_status_raw)
        updated = report.model_copy(
            update={
                "report_status": final_status,
                "resolution_summary": event.get("resolution_summary") or report.resolution_summary,
                "updated_at": now,
            }
        )
        report_repo.save(updated)
        report_repo.write_audit_log(
            university_id=report.university_id,
            actor_id=str(event.get("reviewed_by", "SYSTEM_WORKFLOW")),
            action="REPORT_WORKFLOW_CLOSED",
            target_id=report_id,
            details={"final_status": final_status.value},
        )
        return {"report_id": report_id, "report_status": final_status.value}

    logger.warning("Unknown report workflow action", extra={"action": action})
    return {"report_id": report_id, "status": "NOOP"}


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    return execute_report_step(event)

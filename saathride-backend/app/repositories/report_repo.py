"""DynamoDB repository for Safety Reports and Admin Audit Logs."""

from typing import Any

from boto3.dynamodb.conditions import Key

from app.models.domain import ReportRecord
from app.models.enums import ReportStatus
from app.repositories.base import from_dynamo_value, to_dynamo_value
from app.utils.exceptions import NotFoundError
from app.utils.security import generate_id, utc_now_iso


class ReportRepository:
    """Single-table access patterns for REPORTS and AUDIT_LOGS."""

    def __init__(self, table: Any) -> None:
        self.table = table

    @staticmethod
    def _to_item(report: ReportRecord) -> dict[str, Any]:
        data = to_dynamo_value(report.model_dump())
        data["PK"] = f"REPORT#{report.report_id}"
        data["SK"] = "METADATA"
        data["entity_type"] = "REPORT"
        data["GSI1PK"] = f"USER#{report.reporter_id}#REPORTS"
        data["GSI1SK"] = f"SUBMITTED#{report.submitted_at}#REPORT#{report.report_id}"
        data["GSI2PK"] = f"UNIV#{report.university_id}#REPORTS"
        data["GSI2SK"] = (
            f"STATUS#{report.report_status.value}#SUBMITTED#{report.submitted_at}#REPORT#{report.report_id}"
        )
        data["GSI3PK"] = "ADMIN_REPORTS"
        data["GSI3SK"] = (
            f"STATUS#{report.report_status.value}#SUBMITTED#{report.submitted_at}#REPORT#{report.report_id}"
        )
        return data

    def create(self, report: ReportRecord) -> ReportRecord:
        self.table.put_item(
            Item=self._to_item(report),
            ConditionExpression="attribute_not_exists(PK)",
        )
        return report

    def save(self, report: ReportRecord) -> ReportRecord:
        self.table.put_item(Item=self._to_item(report))
        return report

    def get_by_id(self, report_id: str) -> ReportRecord | None:
        resp = self.table.get_item(Key={"PK": f"REPORT#{report_id}", "SK": "METADATA"})
        item = resp.get("Item")
        if not item:
            return None
        return ReportRecord.model_validate(from_dynamo_value(item))

    def require_by_id(self, report_id: str) -> ReportRecord:
        report = self.get_by_id(report_id)
        if report is None:
            raise NotFoundError("Report not found.")
        return report

    def list_by_reporter(self, reporter_id: str) -> list[ReportRecord]:
        resp = self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(f"USER#{reporter_id}#REPORTS"),
            ScanIndexForward=False,
        )
        return [ReportRecord.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]

    def list_for_admin(
        self,
        *,
        university_id: str | None = None,
        status: ReportStatus | None = None,
        limit: int = 100,
    ) -> list[ReportRecord]:
        if university_id:
            key_expr = Key("GSI2PK").eq(f"UNIV#{university_id}#REPORTS")
            if status is not None:
                key_expr = key_expr & Key("GSI2SK").begins_with(f"STATUS#{status.value}#")
            resp = self.table.query(
                IndexName="GSI2",
                KeyConditionExpression=key_expr,
                Limit=limit,
                ScanIndexForward=False,
            )
        else:
            key_expr = Key("GSI3PK").eq("ADMIN_REPORTS")
            if status is not None:
                key_expr = key_expr & Key("GSI3SK").begins_with(f"STATUS#{status.value}#")
            resp = self.table.query(
                IndexName="GSI3",
                KeyConditionExpression=key_expr,
                Limit=limit,
                ScanIndexForward=False,
            )
        return [ReportRecord.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]

    def write_audit_log(
        self,
        *,
        university_id: str,
        actor_id: str,
        action: str,
        target_id: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        now = utc_now_iso()
        date_part = now[:10]
        audit_id = generate_id("audit")
        item = to_dynamo_value(
            {
                "PK": f"AUDIT#{university_id}#{date_part}",
                "SK": f"TS#{now}#ID#{audit_id}",
                "entity_type": "AUDIT_LOG",
                "GSI1PK": f"AUDIT_ACTOR#{actor_id}",
                "GSI1SK": f"TS#{now}#ID#{audit_id}",
                "audit_id": audit_id,
                "university_id": university_id,
                "actor_id": actor_id,
                "action": action,
                "target_id": target_id,
                "details": details or {},
                "created_at": now,
            }
        )
        self.table.put_item(Item=item)

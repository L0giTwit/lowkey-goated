"""Amazon EventBridge Scheduler integration for departure reminders."""

import json
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings, get_settings
from app.utils.exceptions import ExternalServiceError
from app.utils.logging import logger
from app.utils.security import utc_now


class EventBridgeSchedulerClient:
    """Manages 24-hour and 2-hour departure reminders via EventBridge Scheduler."""

    REMINDER_OFFSETS = (
        ("24h", timedelta(hours=24)),
        ("2h", timedelta(hours=2)),
    )

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: Any = None
        self.mock_schedules: dict[str, dict[str, Any]] = {}

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = boto3.client("scheduler", region_name=self.settings.aws_region)
        return self._client

    @staticmethod
    def _schedule_name(group_id: str, label: str) -> str:
        # EventBridge Scheduler names allow [0-9a-zA-Z-_.], max 64 chars
        safe_gid = group_id.replace("#", "-")[:45]
        return f"saathride-{safe_gid}-{label}"

    def _compute_departure_dt(self, departure_date: str, window_start: str) -> datetime:
        tz = ZoneInfo(self.settings.campus_timezone)
        naive = datetime.strptime(f"{departure_date} {window_start}", "%Y-%m-%d %H:%M")
        return naive.replace(tzinfo=tz)

    def schedule_group_reminders(
        self,
        *,
        group_id: str,
        university_id: str,
        departure_date: str,
        window_start: str,
        destination_name: str,
        participant_ids: list[str],
    ) -> list[str]:
        """Create or update 24h and 2h schedules, skipping any reminder time already in the past."""
        departure_dt = self._compute_departure_dt(departure_date, window_start)
        now = utc_now()
        created: list[str] = []

        for label, offset in self.REMINDER_OFFSETS:
            fire_at = departure_dt - offset
            schedule_name = self._schedule_name(group_id, label)

            if fire_at.astimezone(now.tzinfo) <= now:
                # Cancel any obsolete schedule if departure moved closer than offset
                self._delete_schedule_if_exists(schedule_name)
                logger.info(
                    "Skipping past departure reminder",
                    extra={"group_id": group_id, "label": label},
                )
                continue

            at_expr = fire_at.strftime("at(%Y-%m-%dT%H:%M:%S)")
            payload = {
                "event_type": "DEPARTURE_REMINDER",
                "reminder_label": label,
                "group_id": group_id,
                "university_id": university_id,
                "destination_name": destination_name,
                "departure_date": departure_date,
                "window_start": window_start,
                "participant_ids": participant_ids,
                "idempotency_key": f"reminder:{group_id}:{label}:{departure_date}:{window_start}",
            }
            self._upsert_schedule(
                schedule_name=schedule_name,
                schedule_expression=at_expr,
                timezone=self.settings.campus_timezone,
                payload=payload,
            )
            created.append(schedule_name)

        return created

    def cancel_group_reminders(self, group_id: str) -> None:
        """Delete scheduled reminders when a group or trip is cancelled."""
        for label, _ in self.REMINDER_OFFSETS:
            self._delete_schedule_if_exists(self._schedule_name(group_id, label))

    def _upsert_schedule(
        self,
        *,
        schedule_name: str,
        schedule_expression: str,
        timezone: str,
        payload: dict[str, Any],
    ) -> None:
        if self.settings.use_inprocess_integrations:
            self.mock_schedules[schedule_name] = {
                "schedule_expression": schedule_expression,
                "timezone": timezone,
                "payload": payload,
            }
            return

        target_arn = self.settings.notification_queue_url or self.settings.notification_lambda_arn
        if not target_arn or not self.settings.eventbridge_scheduler_role_arn:
            logger.warning(
                "EventBridge Scheduler target or role ARN not configured; skipping schedule",
                extra={"schedule_name": schedule_name},
            )
            return

        client = self._get_client()
        kwargs = {
            "Name": schedule_name,
            "GroupName": self.settings.eventbridge_scheduler_group,
            "ScheduleExpression": schedule_expression,
            "ScheduleExpressionTimezone": timezone,
            "FlexibleTimeWindow": {"Mode": "OFF"},
            "ActionAfterCompletion": "DELETE",
            "Target": {
                "Arn": target_arn,
                "RoleArn": self.settings.eventbridge_scheduler_role_arn,
                "Input": json.dumps(payload),
            },
        }
        try:
            client.get_schedule(
                Name=schedule_name,
                GroupName=self.settings.eventbridge_scheduler_group,
            )
            client.update_schedule(**kwargs)
        except ClientError as exc:
            code = exc.response["Error"]["Code"]
            if code == "ResourceNotFoundException":
                try:
                    client.create_schedule(**kwargs)
                except (BotoCoreError, ClientError) as create_exc:
                    raise ExternalServiceError("Failed to create EventBridge schedule.") from create_exc
            else:
                raise ExternalServiceError("Failed to update EventBridge schedule.") from exc

    def _delete_schedule_if_exists(self, schedule_name: str) -> None:
        if self.settings.use_inprocess_integrations:
            self.mock_schedules.pop(schedule_name, None)
            return

        try:
            self._get_client().delete_schedule(
                Name=schedule_name,
                GroupName=self.settings.eventbridge_scheduler_group,
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ResourceNotFoundException":
                logger.warning(
                    "Failed to delete EventBridge schedule",
                    extra={"schedule_name": schedule_name, "error": str(exc)},
                )

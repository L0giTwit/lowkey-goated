"""Notification orchestration service bridging Outbox, SQS, SES, EventBridge, and AppSync."""

from typing import Any

from app.integrations.appsync import AppSyncClient
from app.integrations.eventbridge import EventBridgeSchedulerClient
from app.integrations.ses import SESClient
from app.integrations.sqs import SQSClient
from app.models.domain import NotificationOutboxRecord
from app.repositories.notification_repo import NotificationAndIdempotencyRepository
from app.repositories.user_repo import UserRepository
from app.utils.security import generate_id, utc_now_iso


class NotificationService:
    """Dispatches transactional notifications, reminders, and real-time board/group events."""

    def __init__(
        self,
        *,
        notif_repo: NotificationAndIdempotencyRepository,
        user_repo: UserRepository,
        sqs_client: SQSClient,
        ses_client: SESClient,
        scheduler_client: EventBridgeSchedulerClient,
        appsync_client: AppSyncClient,
    ) -> None:
        self.notif_repo = notif_repo
        self.user_repo = user_repo
        self.sqs_client = sqs_client
        self.ses_client = ses_client
        self.scheduler_client = scheduler_client
        self.appsync_client = appsync_client

    def emit_email_notification(
        self,
        *,
        university_id: str,
        recipient_user_ids: list[str],
        event_type: str,
        subject: str,
        body: str,
        group_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> NotificationOutboxRecord:
        """Persist notification outbox record and enqueue on SQS for async SES delivery."""
        notif_id = generate_id("notif")
        now = utc_now_iso()
        record = NotificationOutboxRecord(
            notification_id=notif_id,
            university_id=university_id,
            group_id=group_id,
            recipient_user_ids=recipient_user_ids,
            event_type=event_type,
            subject=subject,
            body=body,
            status="PENDING",
            channel="EMAIL",
            created_at=now,
            updated_at=now,
        )
        self.notif_repo.save_notification(record)

        emails: list[str] = []
        for uid in recipient_user_ids:
            u = self.user_repo.get_by_id(uid)
            if u is not None:
                emails.append(str(u.university_email))

        payload = {
            "notification_id": notif_id,
            "event_type": event_type,
            "university_id": university_id,
            "group_id": group_id,
            "to_addresses": emails,
            "subject": subject,
            "body": body,
            "idempotency_key": idempotency_key or f"{event_type}:{notif_id}",
        }
        self.sqs_client.send_notification_event(payload)
        return record

    def schedule_departure_reminders(
        self,
        *,
        group_id: str,
        university_id: str,
        departure_date: str,
        window_start: str,
        destination_name: str,
        participant_ids: list[str],
    ) -> list[str]:
        return self.scheduler_client.schedule_group_reminders(
            group_id=group_id,
            university_id=university_id,
            departure_date=departure_date,
            window_start=window_start,
            destination_name=destination_name,
            participant_ids=participant_ids,
        )

    def cancel_departure_reminders(self, group_id: str) -> None:
        self.scheduler_client.cancel_group_reminders(group_id)

    def publish_board_update(
        self,
        *,
        university_id: str,
        event_type: str,
        destination_id: str,
        departure_date: str,
        payload: dict[str, Any],
    ) -> None:
        self.appsync_client.publish_board_event(
            university_id=university_id,
            event_type=event_type,
            destination_id=destination_id,
            departure_date=departure_date,
            payload=payload,
        )

    def publish_group_update(
        self,
        *,
        group_id: str,
        university_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> None:
        self.appsync_client.publish_group_event(
            group_id=group_id,
            university_id=university_id,
            event_type=event_type,
            payload=payload,
        )

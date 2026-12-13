"""SQS and EventBridge Scheduler notification worker Lambda handler."""

import json
from typing import Any

from app.config import Settings, get_settings
from app.integrations.dynamodb import get_table
from app.integrations.ses import SESClient
from app.models.domain import NotificationOutboxRecord
from app.repositories.notification_repo import NotificationAndIdempotencyRepository
from app.repositories.user_repo import UserRepository
from app.utils.logging import logger
from app.utils.security import generate_id, hash_payload, utc_now_iso


def process_notification_payload(
    payload: dict[str, Any],
    *,
    settings: Settings,
    notif_repo: NotificationAndIdempotencyRepository,
    user_repo: UserRepository,
    ses_client: SESClient,
) -> bool:
    """Process one notification or departure reminder idempotently via SES.

    Returns True if newly processed, False if skipped as duplicate.
    """
    event_type = str(payload.get("event_type", "NOTIFICATION"))
    idempotency_key = str(
        payload.get("idempotency_key") or payload.get("notification_id") or hash_payload(json.dumps(payload, sort_keys=True))
    )

    acquired = notif_repo.try_acquire_idempotency_key(
        scope=f"notif_worker:{event_type}",
        key=idempotency_key,
        payload_hash=hash_payload(json.dumps(payload, sort_keys=True)),
    )
    if not acquired:
        logger.info("Skipping duplicate notification event", extra={"idempotency_key": idempotency_key})
        return False

    to_addresses: list[str] = list(payload.get("to_addresses") or [])
    if not to_addresses and payload.get("participant_ids"):
        for uid in payload["participant_ids"]:
            u = user_repo.get_by_id(uid)
            if u is not None:
                to_addresses.append(str(u.university_email))

    subject = str(payload.get("subject") or "")
    body = str(payload.get("body") or "")

    if event_type == "DEPARTURE_REMINDER" and not subject:
        label = payload.get("reminder_label", "upcoming")
        dest = payload.get("destination_name", "your destination")
        dep_date = payload.get("departure_date", "")
        win_start = payload.get("window_start", "")
        subject = f"SaathRide Reminder ({label}): Shared journey to {dest}"
        body = (
            f"Reminder for your confirmed SaathRide group {payload.get('group_id', '')}: "
            f"departure to {dest} on {dep_date} starting at {win_start}."
        )

    now = utc_now_iso()
    notif_id = str(payload.get("notification_id") or generate_id("notif"))
    status = "SENT"
    try:
        if to_addresses:
            ses_client.send_email(to_addresses=to_addresses, subject=subject, body_text=body)
    except Exception:
        status = "FAILED"
        notif_repo.save_notification(
            NotificationOutboxRecord(
                notification_id=notif_id,
                university_id=str(payload.get("university_id", "unknown")),
                group_id=payload.get("group_id"),
                recipient_user_ids=list(payload.get("participant_ids") or []),
                event_type=event_type,
                subject=subject,
                body=body,
                status=status,
                created_at=now,
                updated_at=now,
            )
        )
        raise

    notif_repo.save_notification(
        NotificationOutboxRecord(
            notification_id=notif_id,
            university_id=str(payload.get("university_id", "unknown")),
            group_id=payload.get("group_id"),
            recipient_user_ids=list(payload.get("participant_ids") or []),
            event_type=event_type,
            subject=subject,
            body=body,
            status=status,
            created_at=now,
            updated_at=now,
        )
    )
    return True


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """AWS Lambda entrypoint supporting SQS partial batch failures and direct scheduler events."""
    settings = get_settings()
    table = get_table(settings)
    notif_repo = NotificationAndIdempotencyRepository(table)
    user_repo = UserRepository(table)
    ses_client = SESClient(settings)

    records = event.get("Records")
    if records is None:
        # Direct EventBridge Scheduler invocation
        process_notification_payload(
            event,
            settings=settings,
            notif_repo=notif_repo,
            user_repo=user_repo,
            ses_client=ses_client,
        )
        return {"status": "processed"}

    batch_item_failures: list[dict[str, str]] = []
    for record in records:
        message_id = record.get("messageId", "unknown")
        try:
            body = json.loads(record["body"])
            process_notification_payload(
                body,
                settings=settings,
                notif_repo=notif_repo,
                user_repo=user_repo,
                ses_client=ses_client,
            )
        except Exception as exc:
            logger.error(
                "Notification processing failed for SQS message",
                extra={"message_id": message_id, "error": str(exc)},
            )
            batch_item_failures.append({"itemIdentifier": message_id})

    return {"batchItemFailures": batch_item_failures}

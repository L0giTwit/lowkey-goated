"""DynamoDB repository for Notification Outbox and Idempotency Records."""

import time
from typing import Any

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from app.models.domain import NotificationOutboxRecord
from app.repositories.base import from_dynamo_value, to_dynamo_value


class NotificationAndIdempotencyRepository:
    """Single-table access patterns for NOTIFICATION_OUTBOX and IDEMPOTENCY_RECORDS."""

    def __init__(self, table: Any) -> None:
        self.table = table

    @staticmethod
    def _notif_to_item(record: NotificationOutboxRecord, ttl_seconds: int = 2592000) -> dict[str, Any]:
        data = to_dynamo_value(record.model_dump())
        data["PK"] = f"NOTIF#{record.notification_id}"
        data["SK"] = "METADATA"
        data["entity_type"] = "NOTIFICATION_OUTBOX"
        data["GSI1PK"] = f"GROUP#{record.group_id or 'GENERAL'}#NOTIFS"
        data["GSI1SK"] = f"CREATED#{record.created_at}#NOTIF#{record.notification_id}"
        data["GSI2PK"] = f"NOTIF_STATUS#{record.status}"
        data["GSI2SK"] = f"CREATED#{record.created_at}#NOTIF#{record.notification_id}"
        data["ttl"] = int(time.time()) + ttl_seconds
        return data

    def save_notification(self, record: NotificationOutboxRecord) -> NotificationOutboxRecord:
        self.table.put_item(Item=self._notif_to_item(record))
        return record

    def list_by_status(self, status: str, limit: int = 50) -> list[NotificationOutboxRecord]:
        resp = self.table.query(
            IndexName="GSI2",
            KeyConditionExpression=Key("GSI2PK").eq(f"NOTIF_STATUS#{status}"),
            Limit=limit,
        )
        return [
            NotificationOutboxRecord.model_validate(from_dynamo_value(i))
            for i in resp.get("Items", [])
        ]

    def try_acquire_idempotency_key(
        self,
        *,
        scope: str,
        key: str,
        payload_hash: str,
        ttl_seconds: int = 86400,
    ) -> bool:
        """Return True if newly acquired; False if already processed."""
        try:
            self.table.put_item(
                Item={
                    "PK": f"IDEMP#{scope}#{key}",
                    "SK": "RECORD",
                    "entity_type": "IDEMPOTENCY_RECORD",
                    "payload_hash": payload_hash,
                    "created_at": int(time.time()),
                    "ttl": int(time.time()) + ttl_seconds,
                },
                ConditionExpression="attribute_not_exists(PK)",
            )
            return True
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise

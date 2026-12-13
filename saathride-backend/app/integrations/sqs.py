"""Amazon SQS integration for asynchronous notifications and report processing."""

import json
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings, get_settings
from app.utils.exceptions import ExternalServiceError
from app.utils.logging import logger


class SQSClient:
    """Publishes idempotent event messages to SQS queues."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: Any = None
        self.mock_sent_messages: list[dict[str, Any]] = []

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = boto3.client("sqs", region_name=self.settings.aws_region)
        return self._client

    def send_notification_event(self, payload: dict[str, Any]) -> str:
        return self._send(self.settings.notification_queue_url, payload, "notification")

    def send_report_event(self, payload: dict[str, Any]) -> str:
        return self._send(self.settings.report_queue_url, payload, "report")

    def _send(self, queue_url: str, payload: dict[str, Any], channel: str) -> str:
        if self.settings.use_inprocess_integrations or not queue_url:
            if self.settings.environment not in ("local", "test") and not self.settings.use_inprocess_integrations and not queue_url:
                raise ExternalServiceError(f"SQS queue URL missing for {channel}.")
            self.mock_sent_messages.append({"channel": channel, "payload": payload})
            logger.info("In-process notification event queued", extra={"channel": channel})
            return f"inproc-msg-{len(self.mock_sent_messages)}"

        try:
            resp = self._get_client().send_message(
                QueueUrl=queue_url,
                MessageBody=json.dumps(payload),
            )
            return str(resp["MessageId"])
        except (BotoCoreError, ClientError) as exc:
            logger.error("SQS send_message failed", extra={"channel": channel, "error": str(exc)})
            raise ExternalServiceError("Failed to enqueue background event.") from exc

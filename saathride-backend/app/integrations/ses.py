"""Amazon SES integration for transactional emails and campus notifications."""

from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings, get_settings
from app.utils.exceptions import ExternalServiceError
from app.utils.logging import logger, mask_email


class SESClient:
    """Sends transactional emails via Amazon SES or records them in local/test mode."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: Any = None
        self.mock_sent_emails: list[dict[str, Any]] = []

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = boto3.client("sesv2", region_name=self.settings.aws_region)
        return self._client

    def send_email(self, *, to_addresses: list[str], subject: str, body_text: str) -> str:
        if not to_addresses:
            return ""

        if self.settings.use_mock_aws_integrations:
            if self.settings.environment not in ("local", "test"):
                raise ExternalServiceError("Mock SES is prohibited outside local/test.")
            record = {
                "from": self.settings.ses_sender_email,
                "to": to_addresses,
                "subject": subject,
                "body": body_text,
            }
            self.mock_sent_emails.append(record)
            logger.info(
                "Mock SES email recorded",
                extra={"recipients": [mask_email(a) for a in to_addresses], "subject": subject},
            )
            return f"mock-ses-{len(self.mock_sent_emails)}"

        try:
            resp = self._get_client().send_email(
                FromEmailAddress=self.settings.ses_sender_email,
                Destination={"ToAddresses": to_addresses},
                Content={
                    "Simple": {
                        "Subject": {"Data": subject, "Charset": "UTF-8"},
                        "Body": {"Text": {"Data": body_text, "Charset": "UTF-8"}},
                    }
                },
            )
            return str(resp["MessageId"])
        except (BotoCoreError, ClientError) as exc:
            logger.error("Amazon SES send_email failed", extra={"error": str(exc)})
            raise ExternalServiceError("Failed to send email via Amazon SES.") from exc

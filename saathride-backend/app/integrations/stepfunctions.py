"""AWS Step Functions integration for structured safety report lifecycle."""

import json
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings, get_settings
from app.utils.exceptions import ExternalServiceError
from app.utils.logging import logger


class StepFunctionsClient:
    """Starts report-handling workflows in AWS Step Functions."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: Any = None
        self.mock_executions: list[dict[str, Any]] = []

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = boto3.client("stepfunctions", region_name=self.settings.aws_region)
        return self._client

    def start_report_workflow(self, *, report_id: str, university_id: str, category: str) -> str:
        payload = {
            "report_id": report_id,
            "university_id": university_id,
            "category": category,
        }
        if self.settings.use_inprocess_integrations or not self.settings.report_state_machine_arn:
            self.mock_executions.append(payload)
            logger.info("In-process report workflow started", extra={"report_id": report_id})
            return f"inproc-exec-{report_id}"

        try:
            resp = self._get_client().start_execution(
                stateMachineArn=self.settings.report_state_machine_arn,
                name=f"report-{report_id}",
                input=json.dumps(payload),
            )
            return str(resp["executionArn"])
        except (BotoCoreError, ClientError) as exc:
            logger.error("Step Functions start_execution failed", extra={"error": str(exc)})
            raise ExternalServiceError("Failed to start report review workflow.") from exc

    def send_task_success(self, *, task_token: str, output: dict[str, Any]) -> None:
        if self.settings.use_inprocess_integrations or not task_token:
            return
        try:
            self._get_client().send_task_success(
                taskToken=task_token,
                output=json.dumps(output),
            )
        except (BotoCoreError, ClientError) as exc:
            logger.warning("Step Functions send_task_success failed", extra={"error": str(exc)})

"""AWS AppSync GraphQL real-time event publisher using IAM SigV4 signing."""

import json
from typing import Any

import boto3
import httpx
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

from app.config import Settings, get_settings
from app.utils.logging import logger


class AppSyncClient:
    """Publishes authorised GraphQL mutations to AWS AppSync so subscribers receive updates.

    Security invariant: Report details must NEVER be published to AppSync board or group topics.
    """

    MUTATION_PUBLISH_BOARD_EVENT = """
    mutation PublishBoardEvent($universityId: ID!, $eventType: String!, $destinationId: String!, $departureDate: String!, $payloadJson: AWSJSON!) {
      publishBoardEvent(universityId: $universityId, eventType: $eventType, destinationId: $destinationId, departureDate: $departureDate, payloadJson: $payloadJson) {
        universityId
        eventType
        destinationId
        departureDate
        payloadJson
        publishedAt
      }
    }
    """

    MUTATION_PUBLISH_GROUP_EVENT = """
    mutation PublishGroupEvent($groupId: ID!, $universityId: ID!, $eventType: String!, $payloadJson: AWSJSON!) {
      publishGroupEvent(groupId: $groupId, universityId: $universityId, eventType: $eventType, payloadJson: $payloadJson) {
        groupId
        universityId
        eventType
        payloadJson
        publishedAt
      }
    }
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.mock_published_events: list[dict[str, Any]] = []

    def publish_board_event(
        self,
        *,
        university_id: str,
        event_type: str,
        destination_id: str,
        departure_date: str,
        payload: dict[str, Any],
    ) -> None:
        variables = {
            "universityId": university_id,
            "eventType": event_type,
            "destinationId": destination_id,
            "departureDate": departure_date,
            "payloadJson": json.dumps(payload),
        }
        self._execute("board", self.MUTATION_PUBLISH_BOARD_EVENT, variables)

    def publish_group_event(
        self,
        *,
        group_id: str,
        university_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> None:
        variables = {
            "groupId": group_id,
            "universityId": university_id,
            "eventType": event_type,
            "payloadJson": json.dumps(payload),
        }
        self._execute("group", self.MUTATION_PUBLISH_GROUP_EVENT, variables)

    def _execute(self, channel: str, query: str, variables: dict[str, Any]) -> None:
        if self.settings.use_inprocess_integrations or not self.settings.appsync_graphql_endpoint:
            self.mock_published_events.append(
                {"channel": channel, "variables": variables}
            )
            return

        endpoint = self.settings.appsync_graphql_endpoint
        body = json.dumps({"query": query, "variables": variables})

        session = boto3.Session(region_name=self.settings.aws_region)
        credentials = session.get_credentials()
        if credentials is None:
            logger.warning("No AWS credentials available for AppSync SigV4 signing")
            return

        aws_req = AWSRequest(
            method="POST",
            url=endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
        )
        SigV4Auth(credentials.get_frozen_credentials(), "appsync", self.settings.aws_region).add_auth(
            aws_req
        )

        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.post(endpoint, content=body, headers=dict(aws_req.headers))
                if resp.status_code >= 400:
                    logger.warning(
                        "AppSync publish returned HTTP error",
                        extra={"status_code": resp.status_code, "channel": channel},
                    )
        except httpx.HTTPError as exc:
            logger.warning("AppSync publish network failure", extra={"error": str(exc)})

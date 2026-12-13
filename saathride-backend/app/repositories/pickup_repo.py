"""DynamoDB repository for Approved Pickup Points and Group Pickup Proposals."""

from typing import Any

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from app.models.domain import ApprovedPickupPoint, PickupProposal
from app.repositories.base import from_dynamo_value, to_dynamo_value
from app.utils.exceptions import ConflictError, NotFoundError


class PickupRepository:
    """Single-table access patterns for PICKUP_LOCATIONS and PICKUP_PROPOSALS."""

    def __init__(self, table: Any) -> None:
        self.table = table

    @staticmethod
    def _point_to_item(point: ApprovedPickupPoint) -> dict[str, Any]:
        data = to_dynamo_value(point.model_dump())
        data["PK"] = f"UNIV#{point.university_id}#PICKUPS"
        data["SK"] = f"POINT#{point.point_id}"
        data["entity_type"] = "PICKUP_LOCATION"
        data["GSI1PK"] = f"PICKUP#{point.point_id}"
        data["GSI1SK"] = "METADATA"
        return data

    @staticmethod
    def _proposal_to_item(proposal: PickupProposal) -> dict[str, Any]:
        data = to_dynamo_value(proposal.model_dump())
        data["PK"] = f"GROUP#{proposal.group_id}"
        data["SK"] = f"PICKUP_PROP#{proposal.pickup_proposal_id}"
        data["entity_type"] = "PICKUP_PROPOSAL"
        return data

    def save_approved_point(self, point: ApprovedPickupPoint) -> ApprovedPickupPoint:
        self.table.put_item(Item=self._point_to_item(point))
        return point

    def get_approved_point(self, point_id: str) -> ApprovedPickupPoint | None:
        resp = self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(f"PICKUP#{point_id}")
            & Key("GSI1SK").eq("METADATA"),
            Limit=1,
        )
        items = resp.get("Items", [])
        if not items:
            return None
        return ApprovedPickupPoint.model_validate(from_dynamo_value(items[0]))

    def list_approved_points(
        self, university_id: str, *, active_only: bool = True
    ) -> list[ApprovedPickupPoint]:
        resp = self.table.query(
            KeyConditionExpression=Key("PK").eq(f"UNIV#{university_id}#PICKUPS")
            & Key("SK").begins_with("POINT#"),
        )
        points = [
            ApprovedPickupPoint.model_validate(from_dynamo_value(i))
            for i in resp.get("Items", [])
        ]
        if active_only:
            points = [p for p in points if p.is_active]
        return points

    def create_proposal(self, proposal: PickupProposal) -> PickupProposal:
        self.table.put_item(
            Item=self._proposal_to_item(proposal),
            ConditionExpression="attribute_not_exists(PK)",
        )
        return proposal

    def get_proposal(self, group_id: str, proposal_id: str) -> PickupProposal | None:
        resp = self.table.get_item(
            Key={"PK": f"GROUP#{group_id}", "SK": f"PICKUP_PROP#{proposal_id}"}
        )
        item = resp.get("Item")
        if not item:
            return None
        return PickupProposal.model_validate(from_dynamo_value(item))

    def require_proposal(self, group_id: str, proposal_id: str) -> PickupProposal:
        proposal = self.get_proposal(group_id, proposal_id)
        if proposal is None:
            raise NotFoundError("Pickup proposal not found.")
        return proposal

    def list_group_proposals(self, group_id: str) -> list[PickupProposal]:
        resp = self.table.query(
            KeyConditionExpression=Key("PK").eq(f"GROUP#{group_id}")
            & Key("SK").begins_with("PICKUP_PROP#"),
        )
        proposals = [
            PickupProposal.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])
        ]
        proposals.sort(key=lambda p: p.created_at)
        return proposals

    def save_proposal_optimistic(self, proposal: PickupProposal, expected_version: int) -> PickupProposal:
        """Optimistic concurrency update for proposal voting."""
        try:
            self.table.put_item(
                Item=self._proposal_to_item(proposal),
                ConditionExpression="version = :expected",
                ExpressionAttributeValues={":expected": expected_version},
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ConflictError("Concurrent vote detected on pickup proposal; please retry.") from exc
            raise
        return proposal

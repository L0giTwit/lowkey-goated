"""DynamoDB repository for Shared Ride Groups, Memberships, and Join Requests.

Uses DynamoDB TransactWriteItems and ConditionExpressions to prevent duplicate
memberships, conflicting post-to-group assignments, and group-size overflows.
"""

from typing import Any

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from app.models.domain import GroupMembership, JoinRequest, RideGroup
from app.models.enums import GroupStatus, JoinRequestStatus, PostStatus
from app.repositories.base import (
    from_dynamo_value,
    low_level_client_from_table,
    serialize_item,
    serialize_value,
    to_dynamo_value,
)
from app.utils.exceptions import ConflictError, NotFoundError
from app.utils.security import utc_now_iso


class GroupRepository:
    """Single-table access patterns for RIDE_GROUPS, GROUP_MEMBERSHIPS, and JOIN_REQUESTS."""

    def __init__(self, table: Any, client: Any = None) -> None:
        self.table = table
        self.client = client if client is not None else low_level_client_from_table(table)
        self.table_name = table.name

    @staticmethod
    def _group_to_item(group: RideGroup) -> dict[str, Any]:
        data = to_dynamo_value(group.model_dump())
        data["PK"] = f"GROUP#{group.group_id}"
        data["SK"] = "METADATA"
        data["entity_type"] = "RIDE_GROUP"
        data["GSI1PK"] = f"UNIV#{group.university_id}#GROUPS"
        data["GSI1SK"] = (
            f"DATE#{group.departure_date}#STATUS#{group.group_status.value}#GROUP#{group.group_id}"
        )
        data["GSI2PK"] = (
            f"UNIV#{group.university_id}#DEST#{group.destination_id}#DATE#{group.departure_date}#GROUPS"
        )
        data["GSI2SK"] = f"TIME#{group.departure_window.start}#GROUP#{group.group_id}"
        return data

    @staticmethod
    def _member_to_item(member: GroupMembership) -> dict[str, Any]:
        data = to_dynamo_value(member.model_dump())
        data["PK"] = f"GROUP#{member.group_id}"
        data["SK"] = f"MEMBER#{member.user_id}"
        data["entity_type"] = "GROUP_MEMBERSHIP"
        data["GSI1PK"] = f"USER#{member.user_id}#GROUPS"
        data["GSI1SK"] = f"GROUP#{member.group_id}"
        return data

    @staticmethod
    def _join_req_to_item(req: JoinRequest) -> dict[str, Any]:
        data = to_dynamo_value(req.model_dump())
        data["PK"] = f"GROUP#{req.group_id}"
        data["SK"] = f"JOINREQ#{req.request_id}"
        data["entity_type"] = "JOIN_REQUEST"
        data["GSI1PK"] = f"USER#{req.requester_id}#JOINREQS"
        data["GSI1SK"] = f"CREATED#{req.created_at}#REQ#{req.request_id}"
        data["GSI2PK"] = f"JOINREQ#{req.request_id}"
        data["GSI2SK"] = "METADATA"
        return data

    def create_group_with_organiser_tx(
        self,
        *,
        group: RideGroup,
        membership: GroupMembership,
        post_id: str,
    ) -> RideGroup:
        """Atomically create group, add organiser membership, and bind travel post."""
        now = utc_now_iso()
        transact_items: list[dict[str, Any]] = [
            {
                "Put": {
                    "TableName": self.table_name,
                    "Item": serialize_item(self._group_to_item(group)),
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            },
            {
                "Put": {
                    "TableName": self.table_name,
                    "Item": serialize_item(self._member_to_item(membership)),
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            },
            {
                "Update": {
                    "TableName": self.table_name,
                    "Key": {
                        "PK": serialize_value(f"POST#{post_id}"),
                        "SK": serialize_value("METADATA"),
                    },
                    "UpdateExpression": (
                        "SET post_status = :grouped, active_group_id = :gid, updated_at = :now"
                    ),
                    "ConditionExpression": (
                        "creator_id = :uid AND post_status = :published "
                        "AND attribute_not_exists(active_group_id)"
                    ),
                    "ExpressionAttributeValues": {
                        ":grouped": serialize_value(PostStatus.GROUPED.value),
                        ":gid": serialize_value(group.group_id),
                        ":now": serialize_value(now),
                        ":uid": serialize_value(group.organiser_id),
                        ":published": serialize_value(PostStatus.PUBLISHED.value),
                    },
                }
            },
        ]

        try:
            self.client.transact_write_items(TransactItems=transact_items)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException":
                raise ConflictError(
                    "Travel post is not eligible or is already assigned to an active group."
                ) from exc
            raise
        return group

    def get_group(self, group_id: str) -> RideGroup | None:
        resp = self.table.get_item(Key={"PK": f"GROUP#{group_id}", "SK": "METADATA"})
        item = resp.get("Item")
        if not item:
            return None
        return RideGroup.model_validate(from_dynamo_value(item))

    def require_group(self, group_id: str) -> RideGroup:
        group = self.get_group(group_id)
        if group is None:
            raise NotFoundError("Ride group not found.")
        return group

    def save_group(self, group: RideGroup) -> RideGroup:
        self.table.put_item(Item=self._group_to_item(group))
        return group

    def list_members(self, group_id: str) -> list[GroupMembership]:
        resp = self.table.query(
            KeyConditionExpression=Key("PK").eq(f"GROUP#{group_id}")
            & Key("SK").begins_with("MEMBER#"),
        )
        return [GroupMembership.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]

    def get_membership(self, group_id: str, user_id: str) -> GroupMembership | None:
        resp = self.table.get_item(
            Key={"PK": f"GROUP#{group_id}", "SK": f"MEMBER#{user_id}"}
        )
        item = resp.get("Item")
        if not item:
            return None
        return GroupMembership.model_validate(from_dynamo_value(item))

    def list_user_groups(self, user_id: str) -> list[RideGroup]:
        resp = self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(f"USER#{user_id}#GROUPS"),
        )
        memberships = [
            GroupMembership.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])
        ]
        groups: list[RideGroup] = []
        for m in memberships:
            g = self.get_group(m.group_id)
            if g is not None:
                groups.append(g)
        groups.sort(key=lambda g: (g.departure_date, g.departure_window.start))
        return groups

    def list_university_groups(self, university_id: str, limit: int = 100) -> list[RideGroup]:
        resp = self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(f"UNIV#{university_id}#GROUPS"),
            Limit=limit,
        )
        return [RideGroup.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]

    def create_join_request(self, join_request: JoinRequest) -> JoinRequest:
        self.table.put_item(
            Item=self._join_req_to_item(join_request),
            ConditionExpression="attribute_not_exists(PK)",
        )
        return join_request

    def get_join_request(self, request_id: str) -> JoinRequest | None:
        resp = self.table.query(
            IndexName="GSI2",
            KeyConditionExpression=Key("GSI2PK").eq(f"JOINREQ#{request_id}")
            & Key("GSI2SK").eq("METADATA"),
            Limit=1,
        )
        items = resp.get("Items", [])
        if not items:
            return None
        return JoinRequest.model_validate(from_dynamo_value(items[0]))

    def require_join_request(self, request_id: str) -> JoinRequest:
        req = self.get_join_request(request_id)
        if req is None:
            raise NotFoundError("Join request not found.")
        return req

    def list_group_join_requests(self, group_id: str) -> list[JoinRequest]:
        resp = self.table.query(
            KeyConditionExpression=Key("PK").eq(f"GROUP#{group_id}")
            & Key("SK").begins_with("JOINREQ#"),
        )
        return [JoinRequest.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]

    def list_user_join_requests(self, user_id: str) -> list[JoinRequest]:
        resp = self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(f"USER#{user_id}#JOINREQS"),
        )
        return [JoinRequest.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]

    def accept_join_request_tx(
        self,
        *,
        group: RideGroup,
        join_request: JoinRequest,
        membership: GroupMembership,
    ) -> RideGroup:
        """Atomically accept join request, add member, increment member_count, and bind post if provided."""
        now = utc_now_iso()
        transact_items: list[dict[str, Any]] = [
            {
                "Update": {
                    "TableName": self.table_name,
                    "Key": {
                        "PK": serialize_value(f"GROUP#{group.group_id}"),
                        "SK": serialize_value(f"JOINREQ#{join_request.request_id}"),
                    },
                    "UpdateExpression": "SET #st = :accepted, updated_at = :now",
                    "ConditionExpression": "#st = :pending",
                    "ExpressionAttributeNames": {"#st": "status"},
                    "ExpressionAttributeValues": {
                        ":accepted": serialize_value(JoinRequestStatus.ACCEPTED.value),
                        ":pending": serialize_value(JoinRequestStatus.PENDING.value),
                        ":now": serialize_value(now),
                    },
                }
            },
            {
                "Put": {
                    "TableName": self.table_name,
                    "Item": serialize_item(self._member_to_item(membership)),
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            },
            {
                "Update": {
                    "TableName": self.table_name,
                    "Key": {
                        "PK": serialize_value(f"GROUP#{group.group_id}"),
                        "SK": serialize_value("METADATA"),
                    },
                    "UpdateExpression": (
                        "SET member_ids = list_append(member_ids, :new_member), "
                        "member_count = member_count + :one, updated_at = :now"
                    ),
                    "ConditionExpression": (
                        "member_count < preferred_group_size AND "
                        "(group_status = :forming OR group_status = :awaiting)"
                    ),
                    "ExpressionAttributeValues": {
                        ":new_member": serialize_value([join_request.requester_id]),
                        ":one": serialize_value(1),
                        ":now": serialize_value(now),
                        ":forming": serialize_value(GroupStatus.FORMING.value),
                        ":awaiting": serialize_value(GroupStatus.AWAITING_PICKUP_CONFIRMATION.value),
                    },
                }
            },
        ]

        if join_request.post_id:
            transact_items.append(
                {
                    "Update": {
                        "TableName": self.table_name,
                        "Key": {
                            "PK": serialize_value(f"POST#{join_request.post_id}"),
                            "SK": serialize_value("METADATA"),
                        },
                        "UpdateExpression": (
                            "SET post_status = :grouped, active_group_id = :gid, updated_at = :now"
                        ),
                        "ConditionExpression": (
                            "creator_id = :uid AND post_status = :published "
                            "AND attribute_not_exists(active_group_id)"
                        ),
                        "ExpressionAttributeValues": {
                            ":grouped": serialize_value(PostStatus.GROUPED.value),
                            ":gid": serialize_value(group.group_id),
                            ":now": serialize_value(now),
                            ":uid": serialize_value(join_request.requester_id),
                            ":published": serialize_value(PostStatus.PUBLISHED.value),
                        },
                    }
                }
            )

        try:
            self.client.transact_write_items(TransactItems=transact_items)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException":
                raise ConflictError(
                    "Cannot accept join request: group may be full, closed, duplicate member, or post already grouped."
                ) from exc
            raise

        return self.require_group(group.group_id)

    def reject_join_request(self, join_request: JoinRequest) -> JoinRequest:
        now = utc_now_iso()
        updated = join_request.model_copy(
            update={"status": JoinRequestStatus.REJECTED, "updated_at": now}
        )
        try:
            self.table.put_item(
                Item=self._join_req_to_item(updated),
                ConditionExpression="#st = :pending",
                ExpressionAttributeNames={"#st": "status"},
                ExpressionAttributeValues={":pending": JoinRequestStatus.PENDING.value},
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ConflictError("Join request has already been processed.") from exc
            raise
        return updated

    def leave_group_tx(
        self,
        *,
        group: RideGroup,
        user_id: str,
        membership: GroupMembership,
    ) -> RideGroup:
        """Atomically remove member from group and release their travel post if linked."""
        now = utc_now_iso()
        new_members = [m for m in group.member_ids if m != user_id]
        transact_items: list[dict[str, Any]] = [
            {
                "Delete": {
                    "TableName": self.table_name,
                    "Key": {
                        "PK": serialize_value(f"GROUP#{group.group_id}"),
                        "SK": serialize_value(f"MEMBER#{user_id}"),
                    },
                    "ConditionExpression": "attribute_exists(PK)",
                }
            },
            {
                "Update": {
                    "TableName": self.table_name,
                    "Key": {
                        "PK": serialize_value(f"GROUP#{group.group_id}"),
                        "SK": serialize_value("METADATA"),
                    },
                    "UpdateExpression": (
                        "SET member_ids = :mids, member_count = :mcnt, updated_at = :now"
                    ),
                    "ConditionExpression": "member_count = :expected_cnt",
                    "ExpressionAttributeValues": {
                        ":mids": serialize_value(new_members),
                        ":mcnt": serialize_value(len(new_members)),
                        ":now": serialize_value(now),
                        ":expected_cnt": serialize_value(group.member_count),
                    },
                }
            },
        ]
        if membership.post_id:
            transact_items.append(
                {
                    "Update": {
                        "TableName": self.table_name,
                        "Key": {
                            "PK": serialize_value(f"POST#{membership.post_id}"),
                            "SK": serialize_value("METADATA"),
                        },
                        "UpdateExpression": (
                            "SET post_status = :pub, updated_at = :now REMOVE active_group_id"
                        ),
                        "ConditionExpression": "active_group_id = :gid",
                        "ExpressionAttributeValues": {
                            ":pub": serialize_value(PostStatus.PUBLISHED.value),
                            ":now": serialize_value(now),
                            ":gid": serialize_value(group.group_id),
                        },
                    }
                }
            )
        try:
            self.client.transact_write_items(TransactItems=transact_items)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException":
                raise ConflictError("Concurrent group modification occurred; please retry.") from exc
            raise
        return self.require_group(group.group_id)

    def cancel_group_tx(self, *, group: RideGroup, members: list[GroupMembership]) -> RideGroup:
        """Atomically mark group CANCELLED and release all linked posts back to PUBLISHED."""
        now = utc_now_iso()
        cancelled = group.model_copy(
            update={"group_status": GroupStatus.CANCELLED, "updated_at": now}
        )
        transact_items: list[dict[str, Any]] = [
            {
                "Put": {
                    "TableName": self.table_name,
                    "Item": serialize_item(self._group_to_item(cancelled)),
                }
            }
        ]
        for member in members:
            if member.post_id:
                transact_items.append(
                    {
                        "Update": {
                            "TableName": self.table_name,
                            "Key": {
                                "PK": serialize_value(f"POST#{member.post_id}"),
                                "SK": serialize_value("METADATA"),
                            },
                            "UpdateExpression": (
                                "SET post_status = :pub, updated_at = :now REMOVE active_group_id"
                            ),
                            "ConditionExpression": "active_group_id = :gid",
                            "ExpressionAttributeValues": {
                                ":pub": serialize_value(PostStatus.PUBLISHED.value),
                                ":now": serialize_value(now),
                                ":gid": serialize_value(group.group_id),
                            },
                        }
                    }
                )
        try:
            self.client.transact_write_items(TransactItems=transact_items)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException":
                # Fallback to saving group status even if a member post was already cancelled
                self.save_group(cancelled)
            else:
                raise
        return cancelled

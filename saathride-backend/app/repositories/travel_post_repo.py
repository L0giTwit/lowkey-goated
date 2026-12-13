"""DynamoDB repository for Travel Posts and Term-Break Board queries (no table scans)."""

from typing import Any

from boto3.dynamodb.conditions import Key

from app.models.domain import TravelPost
from app.models.enums import DestinationType, PostStatus
from app.repositories.base import from_dynamo_value, to_dynamo_value
from app.utils.exceptions import NotFoundError


class TravelPostRepository:
    """Single-table access patterns for TRAVEL_POSTS."""

    def __init__(self, table: Any) -> None:
        self.table = table

    @staticmethod
    def _to_item(post: TravelPost) -> dict[str, Any]:
        data = to_dynamo_value(post.model_dump())
        data["PK"] = f"POST#{post.post_id}"
        data["SK"] = "METADATA"
        data["entity_type"] = "TRAVEL_POST"
        data["GSI1PK"] = f"USER#{post.creator_id}#POSTS"
        data["GSI1SK"] = f"DATE#{post.departure_date}#POST#{post.post_id}"
        data["GSI2PK"] = (
            f"UNIV#{post.university_id}#BOARD#{post.destination_type.value}#{post.departure_date}"
        )
        data["GSI2SK"] = (
            f"TIME#{post.departure_window_start}#DEST#{post.destination_id}#POST#{post.post_id}"
        )
        data["GSI3PK"] = (
            f"UNIV#{post.university_id}#DEST#{post.destination_id}#DATE#{post.departure_date}"
        )
        data["GSI3SK"] = f"TIME#{post.departure_window_start}#POST#{post.post_id}"
        return data

    def create(self, post: TravelPost) -> TravelPost:
        self.table.put_item(
            Item=self._to_item(post),
            ConditionExpression="attribute_not_exists(PK)",
        )
        return post

    def save(self, post: TravelPost) -> TravelPost:
        self.table.put_item(Item=self._to_item(post))
        return post

    def get_by_id(self, post_id: str) -> TravelPost | None:
        resp = self.table.get_item(Key={"PK": f"POST#{post_id}", "SK": "METADATA"})
        item = resp.get("Item")
        if not item:
            return None
        return TravelPost.model_validate(from_dynamo_value(item))

    def require_by_id(self, post_id: str) -> TravelPost:
        post = self.get_by_id(post_id)
        if post is None:
            raise NotFoundError("Travel post not found.")
        return post

    def list_by_creator(self, creator_id: str, limit: int = 100) -> list[TravelPost]:
        resp = self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(f"USER#{creator_id}#POSTS"),
            Limit=limit,
            ScanIndexForward=True,
        )
        return [TravelPost.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]

    def query_board_posts(
        self,
        *,
        university_id: str,
        destination_type: DestinationType,
        departure_date: str,
        destination_id: str | None = None,
    ) -> list[TravelPost]:
        """Query board posts using GSI3 (when destination_id known) or GSI2 (by destination_type+date)."""
        if destination_id:
            resp = self.table.query(
                IndexName="GSI3",
                KeyConditionExpression=Key("GSI3PK").eq(
                    f"UNIV#{university_id}#DEST#{destination_id}#DATE#{departure_date}"
                ),
                ScanIndexForward=True,
            )
            posts = [TravelPost.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]
            return [p for p in posts if p.destination_type == destination_type]

        resp = self.table.query(
            IndexName="GSI2",
            KeyConditionExpression=Key("GSI2PK").eq(
                f"UNIV#{university_id}#BOARD#{destination_type.value}#{departure_date}"
            ),
            ScanIndexForward=True,
        )
        return [TravelPost.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]

    def query_matching_candidates(
        self,
        *,
        university_id: str,
        destination_id: str,
        departure_date: str,
    ) -> list[TravelPost]:
        """Retrieve candidate posts for matching algorithm via GSI3."""
        resp = self.table.query(
            IndexName="GSI3",
            KeyConditionExpression=Key("GSI3PK").eq(
                f"UNIV#{university_id}#DEST#{destination_id}#DATE#{departure_date}"
            ),
            ScanIndexForward=True,
        )
        posts = [TravelPost.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]
        return [
            p
            for p in posts
            if p.post_status in (PostStatus.PUBLISHED, PostStatus.GROUPED)
        ]

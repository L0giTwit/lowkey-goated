"""DynamoDB repository for Digital Trip Records and per-user Trip History."""

from typing import Any

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from app.models.domain import TripRecord
from app.repositories.base import (
    from_dynamo_value,
    low_level_client_from_table,
    serialize_item,
    to_dynamo_value,
)
from app.utils.exceptions import ConflictError, NotFoundError


class TripRepository:
    """Single-table access patterns for TRIP_RECORDS."""

    def __init__(self, table: Any, client: Any = None) -> None:
        self.table = table
        self.client = client if client is not None else low_level_client_from_table(table)
        self.table_name = table.name

    @staticmethod
    def _trip_to_item(trip: TripRecord) -> dict[str, Any]:
        data = to_dynamo_value(trip.model_dump())
        data["PK"] = f"TRIP#{trip.trip_id}"
        data["SK"] = "METADATA"
        data["entity_type"] = "TRIP_RECORD"
        data["GSI1PK"] = f"GROUP#{trip.group_id}#TRIP"
        data["GSI1SK"] = f"TRIP#{trip.trip_id}"
        data["GSI2PK"] = f"UNIV#{trip.university_id}#TRIPS"
        data["GSI2SK"] = f"STATUS#{trip.trip_status.value}#DEP#{trip.scheduled_departure}#{trip.trip_id}"
        return data

    @staticmethod
    def _user_trip_index_item(user_id: str, trip: TripRecord) -> dict[str, Any]:
        return {
            "PK": f"USER#{user_id}",
            "SK": f"TRIP#{trip.scheduled_departure}#{trip.trip_id}",
            "entity_type": "USER_TRIP_INDEX",
            "trip_id": trip.trip_id,
            "group_id": trip.group_id,
            "university_id": trip.university_id,
            "trip_status": trip.trip_status.value,
            "scheduled_departure": trip.scheduled_departure,
        }

    def create_trip_tx(self, trip: TripRecord) -> TripRecord:
        """Atomically create trip record and per-participant trip history index items."""
        transact_items: list[dict[str, Any]] = [
            {
                "Put": {
                    "TableName": self.table_name,
                    "Item": serialize_item(self._trip_to_item(trip)),
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            }
        ]
        for uid in trip.participant_ids:
            transact_items.append(
                {
                    "Put": {
                        "TableName": self.table_name,
                        "Item": serialize_item(self._user_trip_index_item(uid, trip)),
                    }
                }
            )
        try:
            self.client.transact_write_items(TransactItems=transact_items)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException":
                raise ConflictError("Trip record already exists for this group.") from exc
            raise
        return trip

    def save(self, trip: TripRecord) -> TripRecord:
        self.table.put_item(Item=self._trip_to_item(trip))
        for uid in trip.participant_ids:
            self.table.put_item(Item=self._user_trip_index_item(uid, trip))
        return trip

    def get_by_id(self, trip_id: str) -> TripRecord | None:
        resp = self.table.get_item(Key={"PK": f"TRIP#{trip_id}", "SK": "METADATA"})
        item = resp.get("Item")
        if not item:
            return None
        return TripRecord.model_validate(from_dynamo_value(item))

    def require_by_id(self, trip_id: str) -> TripRecord:
        trip = self.get_by_id(trip_id)
        if trip is None:
            raise NotFoundError("Trip record not found.")
        return trip

    def get_by_group_id(self, group_id: str) -> TripRecord | None:
        resp = self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(f"GROUP#{group_id}#TRIP"),
            Limit=1,
        )
        items = resp.get("Items", [])
        if not items:
            return None
        return TripRecord.model_validate(from_dynamo_value(items[0]))

    def list_user_trips(self, user_id: str) -> list[TripRecord]:
        resp = self.table.query(
            KeyConditionExpression=Key("PK").eq(f"USER#{user_id}")
            & Key("SK").begins_with("TRIP#"),
            ScanIndexForward=False,
        )
        trips: list[TripRecord] = []
        for idx_item in resp.get("Items", []):
            trip = self.get_by_id(idx_item["trip_id"])
            if trip is not None:
                trips.append(trip)
        return trips

    def list_university_trips(self, university_id: str, limit: int = 100) -> list[TripRecord]:
        resp = self.table.query(
            IndexName="GSI2",
            KeyConditionExpression=Key("GSI2PK").eq(f"UNIV#{university_id}#TRIPS"),
            Limit=limit,
        )
        return [TripRecord.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]

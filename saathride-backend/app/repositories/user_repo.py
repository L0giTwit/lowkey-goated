"""DynamoDB repository for User profiles and admin user management."""

from typing import Any

from boto3.dynamodb.conditions import Key

from app.models.domain import UserProfile
from app.models.enums import UserRole, VerificationStatus
from app.repositories.base import from_dynamo_value, to_dynamo_value
from app.utils.exceptions import NotFoundError
from app.utils.security import utc_now_iso


class UserRepository:
    """Single-table access patterns for USERS."""

    def __init__(self, table: Any) -> None:
        self.table = table

    @staticmethod
    def _to_item(user: UserProfile) -> dict[str, Any]:
        data = to_dynamo_value(user.model_dump())
        data["PK"] = f"USER#{user.user_id}"
        data["SK"] = "PROFILE"
        data["entity_type"] = "USER"
        data["GSI1PK"] = f"UNIV#{user.university_id}#USERS"
        data["GSI1SK"] = f"ROLE#{user.role.value}#USER#{user.user_id}"
        data["GSI2PK"] = f"EMAIL#{user.university_email.lower()}"
        data["GSI2SK"] = "PROFILE"
        return data

    def get_by_id(self, user_id: str) -> UserProfile | None:
        resp = self.table.get_item(Key={"PK": f"USER#{user_id}", "SK": "PROFILE"})
        item = resp.get("Item")
        if not item:
            return None
        return UserProfile.model_validate(from_dynamo_value(item))

    def get_by_email(self, email: str) -> UserProfile | None:
        resp = self.table.query(
            IndexName="GSI2",
            KeyConditionExpression=Key("GSI2PK").eq(f"EMAIL#{email.lower()}")
            & Key("GSI2SK").eq("PROFILE"),
            Limit=1,
        )
        items = resp.get("Items", [])
        if not items:
            return None
        return UserProfile.model_validate(from_dynamo_value(items[0]))

    def save(self, user: UserProfile) -> UserProfile:
        self.table.put_item(Item=self._to_item(user))
        return user

    def update_profile(
        self,
        user_id: str,
        *,
        full_name: str | None = None,
        campus_affiliation: str | None = None,
    ) -> UserProfile:
        user = self.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User profile not found.")

        updates: dict[str, Any] = {"updated_at": utc_now_iso()}
        if full_name is not None:
            updates["full_name"] = full_name
        if campus_affiliation is not None:
            updates["campus_affiliation"] = campus_affiliation

        updated = user.model_copy(update=updates)
        return self.save(updated)

    def update_verification(
        self,
        user_id: str,
        *,
        verification_status: VerificationStatus,
        email_verified: bool | None = None,
        admin_approved: bool | None = None,
    ) -> UserProfile:
        user = self.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found.")

        updates: dict[str, Any] = {
            "verification_status": verification_status,
            "updated_at": utc_now_iso(),
        }
        if email_verified is not None:
            updates["email_verified"] = email_verified
        if admin_approved is not None:
            updates["admin_approved"] = admin_approved

        updated = user.model_copy(update=updates)
        return self.save(updated)

    def list_by_university(
        self,
        university_id: str,
        *,
        role: UserRole | None = None,
        status: VerificationStatus | None = None,
        limit: int = 100,
    ) -> list[UserProfile]:
        key_expr = Key("GSI1PK").eq(f"UNIV#{university_id}#USERS")
        if role is not None:
            key_expr = key_expr & Key("GSI1SK").begins_with(f"ROLE#{role.value}#")

        resp = self.table.query(
            IndexName="GSI1",
            KeyConditionExpression=key_expr,
            Limit=limit,
        )
        users = [UserProfile.model_validate(from_dynamo_value(i)) for i in resp.get("Items", [])]
        if status is not None:
            users = [u for u in users if u.verification_status == status]
        return users

    def save_credential(self, *, email: str, user_id: str, password_hash: str) -> None:
        """Store PBKDF2 password hash separately from UserProfile (never exposed via API)."""
        self.table.put_item(
            Item={
                "PK": f"AUTH#{email.lower()}",
                "SK": "CREDENTIAL",
                "entity_type": "AUTH_CREDENTIAL",
                "user_id": user_id,
                "password_hash": password_hash,
                "updated_at": utc_now_iso(),
            }
        )

    def get_credential(self, email: str) -> dict[str, Any] | None:
        resp = self.table.get_item(
            Key={"PK": f"AUTH#{email.lower()}", "SK": "CREDENTIAL"}
        )
        return resp.get("Item")

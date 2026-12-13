"""Pytest fixtures providing isolated moto DynamoDB tables and FastAPI TestClient."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.config import Settings
from app.integrations.cognito import create_mock_token
from app.integrations.dynamodb import ensure_saathride_table
from app.main import create_app
from app.models.domain import ApprovedPickupPoint, Coordinates, UserProfile
from app.models.enums import PickupCategory, UserRole, VerificationStatus
from app.repositories.pickup_repo import PickupRepository
from app.repositories.user_repo import UserRepository
from app.utils.security import utc_now_iso


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        environment="test",
        storage_backend="dynamodb",
        dynamodb_table_name="saathride-test",
        dynamodb_endpoint_url=None,
        auth_mode="mock",
        use_mock_auth=True,
        routing_mode="deterministic",
        use_mock_routing=True,
        integrations_mode="inprocess",
        use_mock_aws_integrations=True,
        allowed_university_domains="campus.ac.in,university.edu",
        aws_region="ap-south-1",
    )


@pytest.fixture
def aws_mock_env(monkeypatch: pytest.MonkeyPatch) -> Generator[None]:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    with mock_aws():
        yield


@pytest.fixture
def ddb_table(aws_mock_env: None, test_settings: Settings):
    return ensure_saathride_table(test_settings)


@pytest.fixture
def client(ddb_table, test_settings: Settings) -> TestClient:
    app = create_app(settings=test_settings, table=ddb_table)
    return TestClient(app)


@pytest.fixture
def seeded_pickups(ddb_table) -> list[ApprovedPickupPoint]:
    repo = PickupRepository(ddb_table)
    now = utc_now_iso()
    points = [
        ApprovedPickupPoint(
            point_id="pkp-main-gate",
            university_id="univ-001",
            name="University Main Gate",
            approximate_address="Main Campus Entry Gate",
            coordinates=Coordinates(latitude=20.1485, longitude=85.6712),
            category=PickupCategory.CAMPUS_GATE,
            is_active=True,
            created_by="admin-1",
            created_at=now,
            updated_at=now,
        ),
        ApprovedPickupPoint(
            point_id="pkp-hostel-hub",
            university_id="univ-001",
            name="Hostel Quadrangle Hub",
            approximate_address="Central Hostel Circle",
            coordinates=Coordinates(latitude=20.1465, longitude=85.6690),
            category=PickupCategory.HOSTEL_HUB,
            is_active=True,
            created_by="admin-1",
            created_at=now,
            updated_at=now,
        ),
        ApprovedPickupPoint(
            point_id="pkp-far-point",
            university_id="univ-001",
            name="Distant Highway Plaza",
            approximate_address="15km away Highway Stop",
            coordinates=Coordinates(latitude=20.2800, longitude=85.8100),
            category=PickupCategory.PUBLIC_LANDMARK,
            is_active=True,
            created_by="admin-1",
            created_at=now,
            updated_at=now,
        ),
    ]
    for pt in points:
        repo.save_approved_point(pt)
    return points


def make_auth_headers(
    test_settings: Settings,
    *,
    user_id: str,
    email: str,
    university_id: str = "univ-001",
    role: UserRole = UserRole.STUDENT,
    email_verified: bool = True,
    full_name: str = "Test Campus User",
) -> dict[str, str]:
    token = create_mock_token(
        user_id=user_id,
        email=email,
        university_id=university_id,
        role=role,
        email_verified=email_verified,
        full_name=full_name,
        settings=test_settings,
    )
    return {"Authorization": f"Bearer {token}"}


def seed_user_record(
    ddb_table,
    *,
    user_id: str,
    email: str,
    university_id: str = "univ-001",
    role: UserRole = UserRole.STUDENT,
    status: VerificationStatus = VerificationStatus.VERIFIED,
    email_verified: bool = True,
    full_name: str = "Seeded User",
) -> UserProfile:
    now = utc_now_iso()
    profile = UserProfile(
        user_id=user_id,
        full_name=full_name,
        university_email=email,
        university_id=university_id,
        role=role,
        verification_status=status,
        email_verified=email_verified,
        admin_approved=(status == VerificationStatus.VERIFIED),
        created_at=now,
        updated_at=now,
    )
    return UserRepository(ddb_table).save(profile)

"""Unit and API tests for authentication, campus verification, RBAC, and security guards."""

import pytest

from app.config import Settings
from app.models.enums import UserRole, VerificationStatus
from app.utils.logging import sanitize_log_payload
from app.workers.cognito_triggers import post_confirmation_handler, pre_sign_up_handler
from tests.conftest import make_auth_headers, seed_user_record


def test_health_and_swagger_available(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"

    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "/api/v1/travel-posts" in openapi.json()["paths"]


def test_valid_student_and_staff_access(client, test_settings):
    student_headers = make_auth_headers(
        test_settings,
        user_id="stu-1",
        email="alice@campus.ac.in",
        role=UserRole.STUDENT,
        full_name="Alice Student",
    )
    staff_headers = make_auth_headers(
        test_settings,
        user_id="stf-1",
        email="prof.bob@university.edu",
        role=UserRole.STAFF,
        full_name="Prof Bob",
    )

    r1 = client.get("/api/v1/users/me", headers=student_headers)
    assert r1.status_code == 200
    assert r1.json()["role"] == "STUDENT"
    assert r1.json()["verification_status"] == "VERIFIED"

    r2 = client.get("/api/v1/users/me", headers=staff_headers)
    assert r2.status_code == 200
    assert r2.json()["role"] == "STAFF"


def test_invalid_email_domain_rejected(client, test_settings):
    bad_headers = make_auth_headers(
        test_settings,
        user_id="ext-1",
        email="outsider@gmail.com",
        role=UserRole.STUDENT,
    )
    resp = client.get("/api/v1/users/me", headers=bad_headers)
    assert resp.status_code == 403
    assert resp.json()["error_code"] == "INVALID_UNIVERSITY_DOMAIN"


def test_unverified_and_suspended_accounts_rejected(client, ddb_table, test_settings):
    unverified_headers = make_auth_headers(
        test_settings,
        user_id="stu-unv",
        email="unverified@campus.ac.in",
        email_verified=False,
    )
    resp = client.get("/api/v1/travel-posts", headers=unverified_headers)
    assert resp.status_code == 403
    assert resp.json()["error_code"] == "ACCOUNT_UNVERIFIED"

    seed_user_record(
        ddb_table,
        user_id="stu-susp",
        email="suspended@campus.ac.in",
        status=VerificationStatus.SUSPENDED,
    )
    susp_headers = make_auth_headers(
        test_settings,
        user_id="stu-susp",
        email="suspended@campus.ac.in",
    )
    resp_susp = client.get("/api/v1/travel-posts", headers=susp_headers)
    assert resp_susp.status_code == 403
    assert resp_susp.json()["error_code"] == "ACCOUNT_SUSPENDED"


def test_admin_permissions_and_user_verify_suspend(client, ddb_table, test_settings):
    seed_user_record(
        ddb_table,
        user_id="stu-pending",
        email="pending@campus.ac.in",
        status=VerificationStatus.PENDING_ADMIN_APPROVAL,
    )
    student_headers = make_auth_headers(
        test_settings, user_id="stu-1", email="alice@campus.ac.in", role=UserRole.STUDENT
    )
    admin_headers = make_auth_headers(
        test_settings, user_id="adm-1", email="admin@campus.ac.in", role=UserRole.ADMIN
    )

    # Non-admin blocked from admin endpoints
    assert client.get("/api/v1/admin/users", headers=student_headers).status_code == 403

    # Admin verifies pending user
    verify_resp = client.post(
        "/api/v1/admin/users/stu-pending/verify",
        json={"reason": "Confirmed campus ID"},
        headers=admin_headers,
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["verification_status"] == "VERIFIED"

    # Admin suspends user
    susp_resp = client.post(
        "/api/v1/admin/users/stu-pending/suspend",
        json={"reason": "Repeated no-shows"},
        headers=admin_headers,
    )
    assert susp_resp.status_code == 200
    assert susp_resp.json()["verification_status"] == "SUSPENDED"


def test_mock_flags_forbidden_in_production():
    with pytest.raises(ValueError, match="USE_MOCK_AUTH"):
        Settings(
            environment="prod",
            use_mock_auth=True,
            cognito_user_pool_id="pool-1",
            cognito_app_client_id="client-1",
        )
    with pytest.raises(ValueError, match="USE_MOCK_ROUTING"):
        Settings(
            environment="prod",
            use_mock_routing=True,
            cognito_user_pool_id="pool-1",
            cognito_app_client_id="client-1",
        )


def test_cognito_triggers_domain_enforcement_and_provisioning(ddb_table, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DYNAMODB_TABLE_NAME", "saathride-test")
    monkeypatch.setenv("ALLOWED_UNIVERSITY_DOMAINS", "campus.ac.in")
    monkeypatch.setenv("USE_MOCK_AUTH", "true")
    monkeypatch.setenv("USE_MOCK_ROUTING", "true")
    monkeypatch.setenv("USE_MOCK_AWS_INTEGRATIONS", "true")

    from app.config import get_settings

    get_settings.cache_clear()

    with pytest.raises(ValueError, match="verified university email domains"):
        pre_sign_up_handler({"request": {"userAttributes": {"email": "bad@yahoo.com"}}}, None)

    allowed_ev = pre_sign_up_handler(
        {"request": {"userAttributes": {"email": "ok@campus.ac.in"}}}, None
    )
    assert allowed_ev["response"]["autoVerifyEmail"] is False

    post_confirmation_handler(
        {
            "userName": "cog-user-1",
            "request": {
                "userAttributes": {
                    "sub": "cog-user-1",
                    "email": "ok@campus.ac.in",
                    "name": "Cognito Student",
                    "custom:university_id": "univ-001",
                    "custom:role": "STUDENT",
                }
            },
        },
        None,
    )
    get_settings.cache_clear()


def test_sensitive_log_sanitization():
    sanitized = sanitize_log_payload(
        {
            "authorization": "Bearer eyJabc.eyJdef.ghi",
            "email": "alice@campus.ac.in",
            "latitude": 20.1485123,
            "longitude": 85.6712987,
        }
    )
    assert sanitized["authorization"] == "***REDACTED***"
    assert sanitized["email"] == "a***@campus.ac.in"
    assert sanitized["latitude"] == 20.15
    assert sanitized["longitude"] == 85.67

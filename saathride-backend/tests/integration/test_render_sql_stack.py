"""End-to-end tests for the Render-compatible SQL + built-in JWT auth stack."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.integrations.sql_store import _normalize_database_url
from app.main import create_app


def test_render_postgres_url_normalization():
    assert (
        _normalize_database_url("postgres://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert (
        _normalize_database_url("postgresql://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert _normalize_database_url("sqlite:///./saathride.db") == "sqlite:///./saathride.db"


def test_prod_builtin_auth_requires_strong_jwt_secret():
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(
            environment="prod",
            storage_backend="sql",
            auth_mode="builtin",
            jwt_secret="too-short",
        )


def test_render_sql_stack_end_to_end_workflow(tmp_path):
    db_file = tmp_path / "render_test.db"
    cfg = Settings(
        environment="prod",
        storage_backend="sql",
        database_url=f"sqlite:///{db_file.as_posix()}",
        auth_mode="builtin",
        jwt_secret="super-strong-render-jwt-secret-key-2026",
        routing_mode="deterministic",
        integrations_mode="inprocess",
        auto_seed_demo=True,
        allowed_university_domains="campus.ac.in,university.edu",
    )
    app = create_app(settings=cfg)

    with TestClient(app) as tc:
        # 1. Health reports SQL + builtin mode, and "/" serves the frontend UI
        ui_resp = tc.get("/")
        assert ui_resp.status_code == 200
        assert "SaathRide" in ui_resp.text
        assert tc.get("/styles.css").status_code == 200
        assert tc.get("/app.js").status_code == 200

        health = tc.get("/health")
        assert health.status_code == 200
        assert health.json()["storage_backend"] == "sql"
        assert health.json()["auth_mode"] == "builtin"

        # 2. Invalid email domain rejected on register
        bad_reg = tc.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Outsider",
                "university_email": "outsider@gmail.com",
                "password": "Password@123",
            },
        )
        assert bad_reg.status_code == 403

        # 3. Valid registration + login
        reg1 = tc.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Render Student 1",
                "university_email": "render1@campus.ac.in",
                "password": "Password@123",
                "role": "STUDENT",
            },
        )
        assert reg1.status_code == 201
        tok1 = reg1.json()["access_token"]
        assert "password" not in reg1.json()["user"]
        h1 = {"Authorization": f"Bearer {tok1}"}

        # Wrong password rejected
        bad_login = tc.post(
            "/api/v1/auth/login",
            json={"university_email": "render1@campus.ac.in", "password": "wrong"},
        )
        assert bad_login.status_code == 401

        # Seeded user login works via auto_seed_demo=True
        demo_login = tc.post(
            "/api/v1/auth/login",
            json={
                "university_email": "student2@campus.ac.in",
                "password": "SaathRideDemo#2026",
            },
        )
        assert demo_login.status_code == 200
        h2 = {"Authorization": f"Bearer {demo_login.json()['access_token']}"}

        # 4. Travel post -> Match -> Group -> Join -> Accept -> Pickup Vote -> Confirm -> Trip -> Report
        dep_date = (date.today() + timedelta(days=4)).isoformat()
        p1 = tc.post(
            "/api/v1/travel-posts",
            json={
                "origin_area": "Hostel Block A",
                "origin_coordinates": {"latitude": 20.1462, "longitude": 85.6688},
                "destination_type": "RAILWAY_STATION",
                "destination_name": "Bhubaneswar Railway Station",
                "destination_id": "dest-rly-bbs",
                "destination_coordinates": {"latitude": 20.2669, "longitude": 85.8435},
                "departure_date": dep_date,
                "departure_window_start": "06:00",
                "departure_window_end": "07:30",
                "approximate_number_of_travellers": 1,
                "preferred_pickup_area": "University Main Gate",
            },
            headers=h1,
        ).json()["post_id"]

        p2 = tc.post(
            "/api/v1/travel-posts",
            json={
                "origin_area": "Hostel Block B",
                "origin_coordinates": {"latitude": 20.1480, "longitude": 85.6705},
                "destination_type": "RAILWAY_STATION",
                "destination_name": "Bhubaneswar Railway Station",
                "destination_id": "dest-rly-bbs",
                "destination_coordinates": {"latitude": 20.2669, "longitude": 85.8435},
                "departure_date": dep_date,
                "departure_window_start": "06:15",
                "departure_window_end": "07:45",
                "approximate_number_of_travellers": 1,
                "preferred_pickup_area": "University Main Gate",
            },
            headers=h2,
        ).json()["post_id"]

        matches = tc.get(f"/api/v1/travel-posts/{p1}/matches", headers=h1)
        assert matches.status_code == 200
        assert any(m["post_id"] == p2 for m in matches.json()["matches"])

        grp = tc.post(
            "/api/v1/groups",
            json={"post_id": p1, "preferred_group_size": 2},
            headers=h1,
        )
        assert grp.status_code == 201
        gid = grp.json()["group_id"]

        # Duplicate group creation with same post fails atomically
        assert tc.post("/api/v1/groups", json={"post_id": p1}, headers=h1).status_code == 409

        jreq = tc.post(
            f"/api/v1/groups/{gid}/join", json={"post_id": p2}, headers=h2
        ).json()["request_id"]
        acc = tc.post(f"/api/v1/join-requests/{jreq}/accept", headers=h1)
        assert acc.status_code == 200
        assert acc.json()["member_count"] == 2

        prop_id = tc.post(
            f"/api/v1/groups/{gid}/pickup-proposals",
            json={"pickup_point_id": "pkp-main-gate"},
            headers=h1,
        ).json()["pickup_proposal_id"]

        tc.post(
            f"/api/v1/groups/{gid}/pickup-proposals/{prop_id}/vote",
            json={"vote": "APPROVE"},
            headers=h2,
        )
        conf = tc.post(f"/api/v1/groups/{gid}/confirm-pickup", headers=h1)
        assert conf.status_code == 200
        trip_id = conf.json()["trip"]["trip_id"]

        comp = tc.post(f"/api/v1/trips/{trip_id}/complete", headers=h1)
        assert comp.status_code == 200
        assert comp.json()["trip_status"] == "COMPLETED"

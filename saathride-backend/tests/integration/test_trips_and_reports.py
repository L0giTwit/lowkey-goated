"""Integration tests for Trip Records and Safety Reporting subsystems."""

from datetime import date, timedelta

from app.models.enums import UserRole
from tests.conftest import make_auth_headers


def _confirm_sample_group(client, test_settings):
    u1_h = make_auth_headers(test_settings, user_id="u1", email="u1@campus.ac.in")
    u2_h = make_auth_headers(test_settings, user_id="u2", email="u2@campus.ac.in")
    dep_date = (date.today() + timedelta(days=5)).isoformat()

    p1 = client.post(
        "/api/v1/travel-posts",
        json={
            "origin_area": "Hostel A",
            "origin_coordinates": {"latitude": 20.146, "longitude": 85.669},
            "destination_type": "AIRPORT",
            "destination_name": "City Airport",
            "destination_id": "dest-air-1",
            "destination_coordinates": {"latitude": 20.244, "longitude": 85.817},
            "departure_date": dep_date,
            "departure_window_start": "08:00",
            "departure_window_end": "09:30",
            "approximate_number_of_travellers": 1,
            "preferred_pickup_area": "Main Gate",
        },
        headers=u1_h,
    ).json()["post_id"]

    gid = client.post("/api/v1/groups", json={"post_id": p1}, headers=u1_h).json()["group_id"]
    jreq = client.post(f"/api/v1/groups/{gid}/join", json={}, headers=u2_h).json()["request_id"]
    client.post(f"/api/v1/join-requests/{jreq}/accept", headers=u1_h)

    prop_id = client.post(
        f"/api/v1/groups/{gid}/pickup-proposals",
        json={"pickup_point_id": "pkp-main-gate"},
        headers=u1_h,
    ).json()["pickup_proposal_id"]
    client.post(
        f"/api/v1/groups/{gid}/pickup-proposals/{prop_id}/vote",
        json={"vote": "APPROVE"},
        headers=u2_h,
    )
    conf = client.post(f"/api/v1/groups/{gid}/confirm-pickup", headers=u1_h)
    return u1_h, u2_h, gid, conf.json()["trip"]["trip_id"]


def test_trip_lifecycle_and_history(client, seeded_pickups, test_settings):
    u1_h, u2_h, _, trip_id = _confirm_sample_group(client, test_settings)
    outsider_h = make_auth_headers(test_settings, user_id="u9", email="u9@campus.ac.in")

    # Non-participant cannot view trip
    assert client.get(f"/api/v1/trips/{trip_id}", headers=outsider_h).status_code == 403

    # Participant sees trip in history
    hist = client.get("/api/v1/trips/my", headers=u2_h)
    assert hist.status_code == 200
    assert any(t["trip_id"] == trip_id for t in hist.json())

    # Departure confirmation
    dep = client.post(f"/api/v1/trips/{trip_id}/confirm-departure", headers=u1_h)
    assert dep.status_code == 200
    assert dep.json()["trip_status"] == "DEPARTED"

    # Cannot cancel after departure
    assert client.post(f"/api/v1/trips/{trip_id}/cancel", headers=u1_h).status_code == 409

    # Completion
    comp = client.post(f"/api/v1/trips/{trip_id}/complete", headers=u2_h)
    assert comp.status_code == 200
    assert comp.json()["trip_status"] == "COMPLETED"
    assert comp.json()["completed_at"] is not None


def test_trip_cancellation_before_departure(client, seeded_pickups, test_settings):
    u1_h, _, _, trip_id = _confirm_sample_group(client, test_settings)
    cancel_resp = client.post(f"/api/v1/trips/{trip_id}/cancel", headers=u1_h)
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["trip_status"] == "CANCELLED"


def test_reporting_privacy_and_admin_resolution(client, seeded_pickups, test_settings):
    u1_h, u2_h, gid, trip_id = _confirm_sample_group(client, test_settings)
    admin_h = make_auth_headers(
        test_settings, user_id="adm-1", email="admin@campus.ac.in", role=UserRole.ADMIN
    )

    rep = client.post(
        "/api/v1/reports",
        json={
            "reported_user_id": "u2",
            "group_id": gid,
            "trip_id": trip_id,
            "category": "UNSAFE_PICKUP_POINT",
            "description": "Pickup zone lighting was out on arrival; please inspect.",
        },
        headers=u1_h,
    )
    assert rep.status_code == 201
    report_id = rep.json()["report_id"]
    assert "admin_notes" not in rep.json()

    # Reporter sees own report; other user does not
    assert len(client.get("/api/v1/reports/my", headers=u1_h).json()) == 1
    assert len(client.get("/api/v1/reports/my", headers=u2_h).json()) == 0

    # Non-admin blocked from admin report dashboard
    assert client.get("/api/v1/admin/reports", headers=u1_h).status_code == 403

    # Admin reviews and resolves
    upd = client.patch(
        f"/api/v1/admin/reports/{report_id}",
        json={
            "report_status": "RESOLVED",
            "admin_notes": "Coordinated with campus security to fix street lamp.",
            "resolution_summary": "Lighting restored at pickup zone.",
        },
        headers=admin_h,
    )
    assert upd.status_code == 200
    assert upd.json()["report_status"] == "RESOLVED"
    assert upd.json()["reviewed_by"] == "adm-1"

    # Dashboard reflects counts cleanly
    dash = client.get("/api/v1/admin/dashboard", headers=admin_h)
    assert dash.status_code == 200
    assert dash.json()["approved_pickup_points"] == 3

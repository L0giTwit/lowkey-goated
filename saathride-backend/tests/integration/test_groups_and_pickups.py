"""Integration tests for shared ride groups, concurrent rules, and pickup confirmation."""

from datetime import date, timedelta

from tests.conftest import make_auth_headers


def _create_post(client, headers, dep_date: str, lat: float = 20.1465, lon: float = 85.6690) -> str:
    resp = client.post(
        "/api/v1/travel-posts",
        json={
            "origin_area": "Hostel Zone",
            "origin_coordinates": {"latitude": lat, "longitude": lon},
            "destination_type": "RAILWAY_STATION",
            "destination_name": "Main Railway Station",
            "destination_id": "dest-rly-1",
            "destination_coordinates": {"latitude": 20.2669, "longitude": 85.8435},
            "departure_date": dep_date,
            "departure_window_start": "06:00",
            "departure_window_end": "07:30",
            "approximate_number_of_travellers": 1,
            "preferred_pickup_area": "Main Gate",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.json()["post_id"]


def test_group_creation_join_limits_and_pickup_confirmation_flow(
    client, seeded_pickups, test_settings
):
    u1_h = make_auth_headers(test_settings, user_id="u1", email="u1@campus.ac.in", full_name="User One")
    u2_h = make_auth_headers(test_settings, user_id="u2", email="u2@campus.ac.in", full_name="User Two")
    u3_h = make_auth_headers(test_settings, user_id="u3", email="u3@campus.ac.in", full_name="User Three")
    dep_date = (date.today() + timedelta(days=5)).isoformat()

    p1 = _create_post(client, u1_h, dep_date)
    p2 = _create_post(client, u2_h, dep_date)
    p3 = _create_post(client, u3_h, dep_date)

    # Create group with size limit = 2
    g_resp = client.post(
        "/api/v1/groups",
        json={"post_id": p1, "preferred_group_size": 2, "proposed_pickup_point_ids": ["pkp-main-gate"]},
        headers=u1_h,
    )
    assert g_resp.status_code == 201
    group_id = g_resp.json()["group_id"]

    # Duplicate group creation with same post prevented
    assert (
        client.post("/api/v1/groups", json={"post_id": p1}, headers=u1_h).status_code == 409
    )

    # u2 requests to join
    j2 = client.post(
        f"/api/v1/groups/{group_id}/join",
        json={"post_id": p2, "message": "Same train timing"},
        headers=u2_h,
    )
    assert j2.status_code == 201
    req2_id = j2.json()["request_id"]

    # Duplicate join request by u2 prevented
    assert (
        client.post(
            f"/api/v1/groups/{group_id}/join", json={"post_id": p2}, headers=u2_h
        ).status_code
        == 409
    )

    # Non-organiser cannot accept
    assert client.post(f"/api/v1/join-requests/{req2_id}/accept", headers=u2_h).status_code == 403

    # Organiser accepts u2 -> group now full (2/2)
    acc = client.post(f"/api/v1/join-requests/{req2_id}/accept", headers=u1_h)
    assert acc.status_code == 200
    assert acc.json()["member_count"] == 2

    # u3 blocked because group size limit (2) reached
    j3 = client.post(
        f"/api/v1/groups/{group_id}/join", json={"post_id": p3}, headers=u3_h
    )
    assert j3.status_code == 409

    # Personal residential address rejected for pickup proposal
    bad_prop = client.post(
        f"/api/v1/groups/{group_id}/pickup-proposals",
        json={
            "location_name": "Flat No 402 Sunshine Apartment",
            "approximate_address": "Apartment Block 4",
            "coordinates": {"latitude": 20.15, "longitude": 85.67},
        },
        headers=u1_h,
    )
    assert bad_prop.status_code == 422

    # u1 proposes approved public pickup point -> u2 rejects -> alternative proposed -> both approve -> confirm
    prop1 = client.post(
        f"/api/v1/groups/{group_id}/pickup-proposals",
        json={"pickup_point_id": "pkp-hostel-hub"},
        headers=u1_h,
    )
    assert prop1.status_code == 201
    prop1_id = prop1.json()["pickup_proposal_id"]

    # Unauthorised u3 cannot vote
    assert (
        client.post(
            f"/api/v1/groups/{group_id}/pickup-proposals/{prop1_id}/vote",
            json={"vote": "APPROVE"},
            headers=u3_h,
        ).status_code
        == 403
    )

    # u2 rejects first proposal
    rej_vote = client.post(
        f"/api/v1/groups/{group_id}/pickup-proposals/{prop1_id}/vote",
        json={"vote": "REJECT"},
        headers=u2_h,
    )
    assert rej_vote.status_code == 200
    assert rej_vote.json()["approval_status"] == "REJECTED"

    # Alternative proposal by u2 for University Main Gate
    prop2 = client.post(
        f"/api/v1/groups/{group_id}/pickup-proposals",
        json={"pickup_point_id": "pkp-main-gate"},
        headers=u2_h,
    )
    assert prop2.status_code == 201
    prop2_id = prop2.json()["pickup_proposal_id"]

    # Confirm fails before unanimous approval
    assert (
        client.post(
            f"/api/v1/groups/{group_id}/confirm-pickup",
            json={"proposal_id": prop2_id},
            headers=u1_h,
        ).status_code
        == 409
    )

    # u1 approves -> APPROVED
    app_vote = client.post(
        f"/api/v1/groups/{group_id}/pickup-proposals/{prop2_id}/vote",
        json={"vote": "APPROVE"},
        headers=u1_h,
    )
    assert app_vote.status_code == 200
    assert app_vote.json()["approval_status"] == "APPROVED"

    # Organiser confirms pickup -> group CONFIRMED & trip record generated
    conf = client.post(
        f"/api/v1/groups/{group_id}/confirm-pickup",
        json={"proposal_id": prop2_id},
        headers=u1_h,
    )
    assert conf.status_code == 200
    assert conf.json()["group"]["group_status"] == "CONFIRMED"
    assert conf.json()["trip"]["trip_status"] == "CONFIRMED"
    assert conf.json()["trip"]["confirmed_pickup_point"]["point_id"] == "pkp-main-gate"


def test_leave_reject_and_cancel_group(client, seeded_pickups, test_settings):
    u1_h = make_auth_headers(test_settings, user_id="u1", email="u1@campus.ac.in")
    u2_h = make_auth_headers(test_settings, user_id="u2", email="u2@campus.ac.in")
    u3_h = make_auth_headers(test_settings, user_id="u3", email="u3@campus.ac.in")
    dep_date = (date.today() + timedelta(days=6)).isoformat()

    p1 = _create_post(client, u1_h, dep_date)
    p2 = _create_post(client, u2_h, dep_date)
    p3 = _create_post(client, u3_h, dep_date)

    gid = client.post(
        "/api/v1/groups", json={"post_id": p1, "preferred_group_size": 4}, headers=u1_h
    ).json()["group_id"]

    req2 = client.post(
        f"/api/v1/groups/{gid}/join", json={"post_id": p2}, headers=u2_h
    ).json()["request_id"]
    req3 = client.post(
        f"/api/v1/groups/{gid}/join", json={"post_id": p3}, headers=u3_h
    ).json()["request_id"]

    # Reject u3
    rej = client.post(f"/api/v1/join-requests/{req3}/reject", headers=u1_h)
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    # Accept u2, then u2 leaves (releases p2 back to PUBLISHED)
    client.post(f"/api/v1/join-requests/{req2}/accept", headers=u1_h)
    left = client.post(f"/api/v1/groups/{gid}/leave", headers=u2_h)
    assert left.status_code == 200
    assert left.json()["member_count"] == 1
    assert client.get(f"/api/v1/travel-posts/{p2}", headers=u2_h).json()["post_status"] == "PUBLISHED"

    # Organiser cancels group -> joining cancelled group fails
    cancelled = client.post(f"/api/v1/groups/{gid}/cancel", headers=u1_h)
    assert cancelled.status_code == 200
    assert cancelled.json()["group_status"] == "CANCELLED"
    assert (
        client.post(f"/api/v1/groups/{gid}/join", json={"post_id": p2}, headers=u2_h).status_code
        == 409
    )

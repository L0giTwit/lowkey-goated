"""Integration tests for travel posts and the term-break travel board."""

from datetime import date, timedelta

from tests.conftest import make_auth_headers


def test_travel_post_lifecycle_and_ownership(client, test_settings):
    u1_headers = make_auth_headers(test_settings, user_id="u1", email="u1@campus.ac.in")
    u2_headers = make_auth_headers(test_settings, user_id="u2", email="u2@campus.ac.in")
    dep_date = (date.today() + timedelta(days=5)).isoformat()

    # Invalid past date rejected
    bad_date_resp = client.post(
        "/api/v1/travel-posts",
        json={
            "origin_area": "Hostel A",
            "origin_coordinates": {"latitude": 20.146, "longitude": 85.668},
            "destination_type": "RAILWAY_STATION",
            "destination_name": "Main Railway Station",
            "destination_id": "dest-rly-1",
            "destination_coordinates": {"latitude": 20.266, "longitude": 85.843},
            "departure_date": "2020-01-01",
            "departure_window_start": "06:00",
            "departure_window_end": "07:30",
            "approximate_number_of_travellers": 1,
            "preferred_pickup_area": "Main Gate",
        },
        headers=u1_headers,
    )
    assert bad_date_resp.status_code == 422

    # Invalid destination type rejected
    bad_dest_resp = client.post(
        "/api/v1/travel-posts",
        json={
            "origin_area": "Hostel A",
            "origin_coordinates": {"latitude": 20.146, "longitude": 85.668},
            "destination_type": "SHOPPING_MALL",
            "destination_name": "Mall",
            "destination_id": "dest-mall",
            "destination_coordinates": {"latitude": 20.266, "longitude": 85.843},
            "departure_date": dep_date,
            "departure_window_start": "06:00",
            "departure_window_end": "07:30",
            "approximate_number_of_travellers": 1,
            "preferred_pickup_area": "Main Gate",
        },
        headers=u1_headers,
    )
    assert bad_dest_resp.status_code == 422

    # Valid creation
    create_resp = client.post(
        "/api/v1/travel-posts",
        json={
            "origin_area": "Hostel A",
            "origin_coordinates": {"latitude": 20.146234, "longitude": 85.668876},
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
        headers=u1_headers,
    )
    assert create_resp.status_code == 201
    post_id = create_resp.json()["post_id"]

    # Non-owner cannot edit or cancel
    assert (
        client.patch(
            f"/api/v1/travel-posts/{post_id}",
            json={"optional_notes": "Hijacked"},
            headers=u2_headers,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/travel-posts/{post_id}", headers=u2_headers).status_code == 403

    # Owner can edit
    patch_resp = client.patch(
        f"/api/v1/travel-posts/{post_id}",
        json={"optional_notes": "1 suitcase"},
        headers=u1_headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["optional_notes"] == "1 suitcase"

    # Owner can cancel
    del_resp = client.delete(f"/api/v1/travel-posts/{post_id}", headers=u1_headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["post_status"] == "CANCELLED"


def test_term_break_board_grouping_filtering_and_privacy(client, test_settings):
    u1_headers = make_auth_headers(test_settings, user_id="u1", email="u1@campus.ac.in")
    u2_headers = make_auth_headers(test_settings, user_id="u2", email="u2@campus.ac.in")
    dep_date = (date.today() + timedelta(days=6)).isoformat()

    for headers, w_start, w_end, dest_type, dest_id, dest_name in [
        (u1_headers, "05:30", "07:00", "RAILWAY_STATION", "dest-rly-1", "Main Railway Station"),
        (u2_headers, "08:00", "10:00", "AIRPORT", "dest-air-1", "City Airport"),
    ]:
        r = client.post(
            "/api/v1/travel-posts",
            json={
                "origin_area": "Campus Hostel",
                "origin_coordinates": {"latitude": 20.146289, "longitude": 85.668812},
                "destination_type": dest_type,
                "destination_name": dest_name,
                "destination_id": dest_id,
                "destination_coordinates": {"latitude": 20.2669, "longitude": 85.8435},
                "departure_date": dep_date,
                "departure_window_start": w_start,
                "departure_window_end": w_end,
                "approximate_number_of_travellers": 1,
                "preferred_pickup_area": "Main Gate",
            },
            headers=headers,
        )
        assert r.status_code == 201

    board_resp = client.get(
        f"/api/v1/term-break-board?departure_date={dep_date}&destination_type=RAILWAY_STATION",
        headers=u1_headers,
    )
    assert board_resp.status_code == 200
    body = board_resp.json()
    assert body["total_posts"] == 1
    post_summary = body["groups"][0]["time_buckets"][0]["slots"][0]["posts"][0]
    # Privacy check: coordinates coarsened to 3 decimals, no creator_id leaked
    assert "creator_id" not in post_summary
    assert post_summary["approximate_origin_coordinates"]["latitude"] == 20.146

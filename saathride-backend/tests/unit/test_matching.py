"""Comprehensive tests for SaathRide's deterministic route-matching engine."""

from datetime import date, timedelta

from app.integrations.location import LocationClient, RouteResult
from app.models.domain import Coordinates, TravelPost, UserProfile
from app.models.enums import DestinationType, PostStatus, UserRole, VerificationStatus
from app.repositories.pickup_repo import PickupRepository
from app.repositories.travel_post_repo import TravelPostRepository
from app.services.matching_service import MatchingService
from app.services.routing_service import RoutingService
from app.utils.security import utc_now_iso


def _make_user(user_id: str, university_id: str = "univ-001") -> UserProfile:
    now = utc_now_iso()
    return UserProfile(
        user_id=user_id,
        full_name=f"User {user_id}",
        university_email=f"{user_id}@campus.ac.in",
        university_id=university_id,
        role=UserRole.STUDENT,
        verification_status=VerificationStatus.VERIFIED,
        email_verified=True,
        admin_approved=True,
        created_at=now,
        updated_at=now,
    )


def _make_post(
    *,
    post_id: str,
    creator_id: str,
    origin_area: str,
    origin_lat: float,
    origin_lon: float,
    dest_id: str = "dest-rly-bbs",
    dest_name: str = "Bhubaneswar Railway Station",
    dest_type: DestinationType = DestinationType.RAILWAY_STATION,
    dest_lat: float = 20.2669,
    dest_lon: float = 85.8435,
    dep_date: str | None = None,
    w_start: str = "06:00",
    w_end: str = "07:30",
    university_id: str = "univ-001",
    status: PostStatus = PostStatus.PUBLISHED,
) -> TravelPost:
    now = utc_now_iso()
    return TravelPost(
        post_id=post_id,
        creator_id=creator_id,
        university_id=university_id,
        origin_area=origin_area,
        origin_coordinates=Coordinates(latitude=origin_lat, longitude=origin_lon),
        destination_type=dest_type,
        destination_name=dest_name,
        destination_id=dest_id,
        destination_coordinates=Coordinates(latitude=dest_lat, longitude=dest_lon),
        departure_date=dep_date or (date.today() + timedelta(days=5)).isoformat(),
        departure_window_start=w_start,
        departure_window_end=w_end,
        approximate_number_of_travellers=1,
        preferred_pickup_area="Main Gate",
        post_status=status,
        created_at=now,
        updated_at=now,
    )


def test_matching_algorithm_ranking_and_explanations(ddb_table, seeded_pickups, test_settings):
    post_repo = TravelPostRepository(ddb_table)
    pickup_repo = PickupRepository(ddb_table)
    routing_svc = RoutingService(LocationClient(test_settings), test_settings)
    matcher = MatchingService(
        post_repo=post_repo,
        pickup_repo=pickup_repo,
        routing_service=routing_svc,
        settings=test_settings,
    )

    u1 = _make_user("u1")
    dep_date = (date.today() + timedelta(days=5)).isoformat()

    # Requester at Hostel Block A
    req_post = _make_post(
        post_id="p-req",
        creator_id="u1",
        origin_area="Hostel Block A",
        origin_lat=20.1462,
        origin_lon=85.6688,
        dep_date=dep_date,
        w_start="06:00",
        w_end="07:30",
    )
    post_repo.create(req_post)

    # Candidate A: different origin along same corridor, high time overlap (best match)
    post_repo.create(
        _make_post(
            post_id="p-cand-best",
            creator_id="u2",
            origin_area="Hostel Block B",
            origin_lat=20.1482,
            origin_lon=85.6708,
            dep_date=dep_date,
            w_start="06:00",
            w_end="07:30",
        )
    )

    # Candidate B: slightly shifted time window & slightly further origin (lower match than A)
    post_repo.create(
        _make_post(
            post_id="p-cand-good",
            creator_id="u3",
            origin_area="Faculty Quarters",
            origin_lat=20.1530,
            origin_lon=85.6770,
            dep_date=dep_date,
            w_start="07:00",
            w_end="08:30",
        )
    )

    # Candidate C: incompatible time window (4 hours later) -> rejected
    post_repo.create(
        _make_post(
            post_id="p-cand-late",
            creator_id="u4",
            origin_area="Hostel Block C",
            origin_lat=20.1468,
            origin_lon=85.6695,
            dep_date=dep_date,
            w_start="12:00",
            w_end="13:30",
        )
    )

    # Candidate D: opposite direction (Cuttack North) -> poor route compatibility & no accessible pickup -> rejected
    post_repo.create(
        _make_post(
            post_id="p-cand-opposite",
            creator_id="u5",
            origin_area="Cuttack North",
            origin_lat=20.4625,
            origin_lon=85.8830,
            dep_date=dep_date,
            w_start="06:00",
            w_end="07:30",
        )
    )

    # Candidate E: cancelled post -> ignored
    post_repo.create(
        _make_post(
            post_id="p-cand-cancelled",
            creator_id="u6",
            origin_area="Hostel Block D",
            origin_lat=20.1470,
            origin_lon=85.6695,
            dep_date=dep_date,
            w_start="06:00",
            w_end="07:30",
            status=PostStatus.CANCELLED,
        )
    )

    # Candidate F: different university -> ignored
    post_repo.create(
        _make_post(
            post_id="p-cand-other-univ",
            creator_id="u7",
            origin_area="Other Campus",
            origin_lat=20.1480,
            origin_lon=85.6710,
            dep_date=dep_date,
            w_start="06:00",
            w_end="07:30",
            university_id="univ-999",
        )
    )

    res = matcher.match_for_post(user=u1, post_id="p-req")
    matched_ids = [m.post_id for m in res.matches]

    assert matched_ids == ["p-cand-best", "p-cand-good"]
    top = res.matches[0]
    assert top.match_score >= res.matches[1].match_score
    assert top.suggested_pickup_point is not None
    assert top.suggested_pickup_point.point_id in ("pkp-main-gate", "pkp-hostel-hub")
    assert top.score_breakdown.route_similarity_method == "HEURISTIC_FALLBACK"
    assert len(top.match_reasons) >= 3


def test_measured_amazon_location_geometry_method(ddb_table, seeded_pickups, test_settings):
    """When Amazon Location returns route geometry, score breakdown marks MEASURED_GEOMETRY_CORRIDOR."""
    class StubAmazonLocationClient(LocationClient):
        def calculate_route(self, origin, destination, travel_mode="Car"):
            return RouteResult(
                distance_km=22.0,
                duration_minutes=35.0,
                geometry_points=[
                    origin,
                    Coordinates(latitude=20.18, longitude=85.72),
                    Coordinates(latitude=20.22, longitude=85.78),
                    destination,
                ],
                source="AMAZON_LOCATION",
            )

    post_repo = TravelPostRepository(ddb_table)
    pickup_repo = PickupRepository(ddb_table)
    routing_svc = RoutingService(StubAmazonLocationClient(test_settings), test_settings)
    matcher = MatchingService(
        post_repo=post_repo,
        pickup_repo=pickup_repo,
        routing_service=routing_svc,
        settings=test_settings,
    )

    dep_date = (date.today() + timedelta(days=4)).isoformat()
    post_repo.create(
        _make_post(
            post_id="p1",
            creator_id="u1",
            origin_area="Hostel A",
            origin_lat=20.1462,
            origin_lon=85.6688,
            dep_date=dep_date,
        )
    )
    post_repo.create(
        _make_post(
            post_id="p2",
            creator_id="u2",
            origin_area="Hostel B",
            origin_lat=20.1482,
            origin_lon=85.6708,
            dep_date=dep_date,
        )
    )

    res = matcher.match_for_post(user=_make_user("u1"), post_id="p1")
    assert len(res.matches) == 1
    assert res.matches[0].score_breakdown.route_similarity_method == "MEASURED_GEOMETRY_CORRIDOR"
    assert res.matches[0].score_breakdown.route_corridor_overlap_ratio == 1.0

"""Synthetic local development seed script for SaathRide.

Populates DynamoDB Local (or configured table) with demonstration data:
- 8 verified student accounts, 2 verified staff accounts, 1 admin account
- 5 approved public campus/city pickup locations
- Railway station & airport travel posts across multiple departure windows and origins
- Compatible and incompatible route scenarios
- Sample groups, pickup proposals, trip records, and safety reports
"""

from datetime import date, timedelta

from app.config import Settings, get_settings
from app.integrations.cognito import create_builtin_token, create_mock_token, hash_password
from app.integrations.dynamodb import ensure_saathride_table, get_table
from app.models.domain import (
    ApprovedPickupPoint,
    Coordinates,
    DepartureWindow,
    GroupMembership,
    PickupPointSummary,
    PickupProposal,
    ReportRecord,
    RideGroup,
    TravelPost,
    TripConfirmationState,
    TripDestination,
    TripRecord,
    UserProfile,
)
from app.models.enums import (
    DestinationType,
    FinalConfirmationStatus,
    GroupStatus,
    PickupApprovalStatus,
    PickupCategory,
    PostStatus,
    ReportCategory,
    ReportStatus,
    TripStatus,
    UserRole,
    VerificationStatus,
)
from app.repositories.group_repo import GroupRepository
from app.repositories.pickup_repo import PickupRepository
from app.repositories.report_repo import ReportRepository
from app.repositories.travel_post_repo import TravelPostRepository
from app.repositories.trip_repo import TripRepository
from app.repositories.user_repo import UserRepository
from app.utils.security import utc_now_iso


def seed_all(table=None, settings: Settings | None = None) -> dict[str, str]:
    """Seed synthetic demo data and return generated JWTs keyed by user_id."""
    cfg = settings or get_settings()
    if table is not None:
        ddb_table = table
    elif cfg.storage_backend == "sql":
        ddb_table = get_table(cfg)
    else:
        ddb_table = ensure_saathride_table(cfg)

    user_repo = UserRepository(ddb_table)
    post_repo = TravelPostRepository(ddb_table)
    group_repo = GroupRepository(ddb_table)
    pickup_repo = PickupRepository(ddb_table)
    trip_repo = TripRepository(ddb_table)
    report_repo = ReportRepository(ddb_table)

    now = utc_now_iso()
    univ_id = "univ-001"
    term_break_date = (date.today() + timedelta(days=7)).isoformat()
    past_trip_date = (date.today() - timedelta(days=3)).isoformat()

    # 1. Users: 1 Admin + 8 Students + 2 Staff (all synthetic)
    demo_users = [
        UserProfile(
            user_id="demo-admin-01",
            full_name="Campus Safety Admin",
            university_email="safety.admin@campus.ac.in",
            university_id=univ_id,
            role=UserRole.ADMIN,
            verification_status=VerificationStatus.VERIFIED,
            email_verified=True,
            admin_approved=True,
            campus_affiliation="Dean of Student Affairs Office",
            created_at=now,
            updated_at=now,
        ),
        *[
            UserProfile(
                user_id=f"demo-student-0{i}",
                full_name=f"Demo Student {i}",
                university_email=f"student{i}@campus.ac.in",
                university_id=univ_id,
                role=UserRole.STUDENT,
                verification_status=VerificationStatus.VERIFIED,
                email_verified=True,
                admin_approved=True,
                campus_affiliation=f"Hostel Block {chr(64 + ((i - 1) % 4) + 1)}",
                created_at=now,
                updated_at=now,
            )
            for i in range(1, 9)
        ],
        UserProfile(
            user_id="demo-staff-01",
            full_name="Prof. Demo Faculty 1",
            university_email="faculty1@campus.ac.in",
            university_id=univ_id,
            role=UserRole.STAFF,
            verification_status=VerificationStatus.VERIFIED,
            email_verified=True,
            admin_approved=True,
            campus_affiliation="School of Computer Science",
            created_at=now,
            updated_at=now,
        ),
        UserProfile(
            user_id="demo-staff-02",
            full_name="Dr. Demo Staff 2",
            university_email="staff2@campus.ac.in",
            university_id=univ_id,
            role=UserRole.STAFF,
            verification_status=VerificationStatus.VERIFIED,
            email_verified=True,
            admin_approved=True,
            campus_affiliation="Academic Administration",
            created_at=now,
            updated_at=now,
        ),
    ]
    demo_password_hash = hash_password("SaathRideDemo#2026")
    for u in demo_users:
        user_repo.save(u)
        user_repo.save_credential(
            email=str(u.university_email),
            user_id=u.user_id,
            password_hash=demo_password_hash,
        )

    # 2. Approved Public Pickup Locations (Campus & Transit Corridor)
    pickup_points = [
        ApprovedPickupPoint(
            point_id="pkp-main-gate",
            university_id=univ_id,
            name="University Main Gate Security Plaza",
            approximate_address="Main Campus Entry Gate, NH-16 Service Road",
            coordinates=Coordinates(latitude=20.1485, longitude=85.6712),
            category=PickupCategory.CAMPUS_GATE,
            is_active=True,
            created_by="demo-admin-01",
            created_at=now,
            updated_at=now,
        ),
        ApprovedPickupPoint(
            point_id="pkp-hostel-quad",
            university_id=univ_id,
            name="Hostel Quadrangle Bus Shelter",
            approximate_address="Central Student Hostel Circle, Campus",
            coordinates=Coordinates(latitude=20.1460, longitude=85.6685),
            category=PickupCategory.HOSTEL_HUB,
            is_active=True,
            created_by="demo-admin-01",
            created_at=now,
            updated_at=now,
        ),
        ApprovedPickupPoint(
            point_id="pkp-faculty-circle",
            university_id=univ_id,
            name="Faculty & Staff Transit Stop",
            approximate_address="Academic Corridor East Gate, Campus",
            coordinates=Coordinates(latitude=20.1510, longitude=85.6745),
            category=PickupCategory.TRANSIT_HUB,
            is_active=True,
            created_by="demo-admin-01",
            created_at=now,
            updated_at=now,
        ),
        ApprovedPickupPoint(
            point_id="pkp-khordha-junction",
            university_id=univ_id,
            name="Argul Crossing Public Bus Stand",
            approximate_address="Argul Junction Highway Stop",
            coordinates=Coordinates(latitude=20.1620, longitude=85.6890),
            category=PickupCategory.PUBLIC_LANDMARK,
            is_active=True,
            created_by="demo-admin-01",
            created_at=now,
            updated_at=now,
        ),
        ApprovedPickupPoint(
            point_id="pkp-kalinga-plaza",
            university_id=univ_id,
            name="Kalinga Nagar Public Square",
            approximate_address="Kalinga Nagar Phase 1 Ring Road Stop",
            coordinates=Coordinates(latitude=20.2450, longitude=85.7580),
            category=PickupCategory.PUBLIC_LANDMARK,
            is_active=True,
            created_by="demo-admin-01",
            created_at=now,
            updated_at=now,
        ),
    ]
    for pt in pickup_points:
        pickup_repo.save_approved_point(pt)

    # Destinations
    railway_coords = Coordinates(latitude=20.2669, longitude=85.8435)
    airport_coords = Coordinates(latitude=20.2444, longitude=85.8178)

    # 3. Travel Posts: compatible corridors + incompatible off-route scenario
    posts = [
        # Student 1 & Student 2 & Staff 1: compatible corridor -> Railway Station (Early Morning)
        TravelPost(
            post_id="seed-post-01",
            creator_id="demo-student-01",
            university_id=univ_id,
            origin_area="Hostel Block A",
            origin_coordinates=Coordinates(latitude=20.1462, longitude=85.6688),
            destination_type=DestinationType.RAILWAY_STATION,
            destination_name="Bhubaneswar Railway Station",
            destination_id="dest-rly-bbs",
            destination_coordinates=railway_coords,
            departure_date=term_break_date,
            departure_window_start="05:30",
            departure_window_end="07:00",
            approximate_number_of_travellers=1,
            preferred_pickup_area="University Main Gate",
            optional_notes="Carrying 1 medium trolley bag",
            post_status=PostStatus.GROUPED,
            active_group_id="seed-grp-01",
            created_at=now,
            updated_at=now,
        ),
        TravelPost(
            post_id="seed-post-02",
            creator_id="demo-student-02",
            university_id=univ_id,
            origin_area="Hostel Block B",
            origin_coordinates=Coordinates(latitude=20.1478, longitude=85.6704),
            destination_type=DestinationType.RAILWAY_STATION,
            destination_name="Bhubaneswar Railway Station",
            destination_id="dest-rly-bbs",
            destination_coordinates=railway_coords,
            departure_date=term_break_date,
            departure_window_start="06:00",
            departure_window_end="07:30",
            approximate_number_of_travellers=1,
            preferred_pickup_area="University Main Gate",
            post_status=PostStatus.GROUPED,
            active_group_id="seed-grp-01",
            created_at=now,
            updated_at=now,
        ),
        TravelPost(
            post_id="seed-post-03",
            creator_id="demo-staff-01",
            university_id=univ_id,
            origin_area="Faculty Quarters East",
            origin_coordinates=Coordinates(latitude=20.1515, longitude=85.6750),
            destination_type=DestinationType.RAILWAY_STATION,
            destination_name="Bhubaneswar Railway Station",
            destination_id="dest-rly-bbs",
            destination_coordinates=railway_coords,
            departure_date=term_break_date,
            departure_window_start="06:00",
            departure_window_end="07:30",
            approximate_number_of_travellers=1,
            preferred_pickup_area="Faculty & Staff Transit Stop",
            post_status=PostStatus.PUBLISHED,
            created_at=now,
            updated_at=now,
        ),
        # Incompatible route scenario: far opposite side (Cuttack North) for same Railway Station
        TravelPost(
            post_id="seed-post-04",
            creator_id="demo-student-03",
            university_id=univ_id,
            origin_area="Cuttack North Off-Campus",
            origin_coordinates=Coordinates(latitude=20.4625, longitude=85.8830),
            destination_type=DestinationType.RAILWAY_STATION,
            destination_name="Bhubaneswar Railway Station",
            destination_id="dest-rly-bbs",
            destination_coordinates=railway_coords,
            departure_date=term_break_date,
            departure_window_start="06:00",
            departure_window_end="07:30",
            approximate_number_of_travellers=1,
            preferred_pickup_area="Cuttack Link Road",
            post_status=PostStatus.PUBLISHED,
            created_at=now,
            updated_at=now,
        ),
        # Morning Railway Station posts
        TravelPost(
            post_id="seed-post-05",
            creator_id="demo-student-04",
            university_id=univ_id,
            origin_area="Hostel Block C",
            origin_coordinates=Coordinates(latitude=20.1455, longitude=85.6675),
            destination_type=DestinationType.RAILWAY_STATION,
            destination_name="Bhubaneswar Railway Station",
            destination_id="dest-rly-bbs",
            destination_coordinates=railway_coords,
            departure_date=term_break_date,
            departure_window_start="08:00",
            departure_window_end="10:00",
            approximate_number_of_travellers=2,
            preferred_pickup_area="Hostel Quadrangle",
            post_status=PostStatus.PUBLISHED,
            created_at=now,
            updated_at=now,
        ),
        # Airport Morning posts (compatible corridor)
        TravelPost(
            post_id="seed-post-06",
            creator_id="demo-student-05",
            university_id=univ_id,
            origin_area="Hostel Block D",
            origin_coordinates=Coordinates(latitude=20.1470, longitude=85.6695),
            destination_type=DestinationType.AIRPORT,
            destination_name="Biju Patnaik International Airport",
            destination_id="dest-air-bbi",
            destination_coordinates=airport_coords,
            departure_date=term_break_date,
            departure_window_start="07:00",
            departure_window_end="09:00",
            approximate_number_of_travellers=1,
            preferred_pickup_area="University Main Gate",
            post_status=PostStatus.PUBLISHED,
            created_at=now,
            updated_at=now,
        ),
        TravelPost(
            post_id="seed-post-07",
            creator_id="demo-student-06",
            university_id=univ_id,
            origin_area="Argul Enclave",
            origin_coordinates=Coordinates(latitude=20.1610, longitude=85.6875),
            destination_type=DestinationType.AIRPORT,
            destination_name="Biju Patnaik International Airport",
            destination_id="dest-air-bbi",
            destination_coordinates=airport_coords,
            departure_date=term_break_date,
            departure_window_start="07:30",
            departure_window_end="09:15",
            approximate_number_of_travellers=1,
            preferred_pickup_area="Argul Crossing Public Bus Stand",
            post_status=PostStatus.PUBLISHED,
            created_at=now,
            updated_at=now,
        ),
        TravelPost(
            post_id="seed-post-08",
            creator_id="demo-staff-02",
            university_id=univ_id,
            origin_area="Campus Administrative Block",
            origin_coordinates=Coordinates(latitude=20.1495, longitude=85.6725),
            destination_type=DestinationType.AIRPORT,
            destination_name="Biju Patnaik International Airport",
            destination_id="dest-air-bbi",
            destination_coordinates=airport_coords,
            departure_date=term_break_date,
            departure_window_start="14:00",
            departure_window_end="16:00",
            approximate_number_of_travellers=1,
            preferred_pickup_area="University Main Gate",
            post_status=PostStatus.PUBLISHED,
            created_at=now,
            updated_at=now,
        ),
    ]
    for p in posts:
        post_repo.save(p)

    # 4. Sample Ride Groups & Memberships
    main_gate_summary = PickupPointSummary(
        point_id="pkp-main-gate",
        name="University Main Gate Security Plaza",
        approximate_address="Main Campus Entry Gate, NH-16 Service Road",
        coordinates=Coordinates(latitude=20.1485, longitude=85.6712),
    )

    grp_1 = RideGroup(
        group_id="seed-grp-01",
        university_id=univ_id,
        organiser_id="demo-student-01",
        destination_id="dest-rly-bbs",
        destination_name="Bhubaneswar Railway Station",
        destination_type=DestinationType.RAILWAY_STATION,
        destination_coordinates=railway_coords,
        departure_date=term_break_date,
        departure_window=DepartureWindow(start="05:30", end="07:00"),
        member_ids=["demo-student-01", "demo-student-02"],
        member_count=2,
        preferred_group_size=4,
        proposed_pickup_points=[main_gate_summary],
        confirmed_pickup_point=None,
        group_status=GroupStatus.AWAITING_PICKUP_CONFIRMATION,
        created_at=now,
        updated_at=now,
    )
    group_repo.save_group(grp_1)
    ddb_table.put_item(
        Item=group_repo._member_to_item(
            GroupMembership(
                group_id="seed-grp-01",
                user_id="demo-student-01",
                university_id=univ_id,
                post_id="seed-post-01",
                role="ORGANISER",
                joined_at=now,
            )
        )
    )
    ddb_table.put_item(
        Item=group_repo._member_to_item(
            GroupMembership(
                group_id="seed-grp-01",
                user_id="demo-student-02",
                university_id=univ_id,
                post_id="seed-post-02",
                role="MEMBER",
                joined_at=now,
            )
        )
    )

    # Confirmed historical group + trip record
    grp_2 = RideGroup(
        group_id="seed-grp-02",
        university_id=univ_id,
        organiser_id="demo-student-07",
        destination_id="dest-air-bbi",
        destination_name="Biju Patnaik International Airport",
        destination_type=DestinationType.AIRPORT,
        destination_coordinates=airport_coords,
        departure_date=past_trip_date,
        departure_window=DepartureWindow(start="09:00", end="10:30"),
        member_ids=["demo-student-07", "demo-student-08"],
        member_count=2,
        preferred_group_size=3,
        proposed_pickup_points=[main_gate_summary],
        confirmed_pickup_point=main_gate_summary,
        group_status=GroupStatus.COMPLETED,
        created_at=now,
        updated_at=now,
    )
    group_repo.save_group(grp_2)
    for uid, role in (("demo-student-07", "ORGANISER"), ("demo-student-08", "MEMBER")):
        ddb_table.put_item(
            Item=group_repo._member_to_item(
                GroupMembership(
                    group_id="seed-grp-02",
                    user_id=uid,
                    university_id=univ_id,
                    role=role,
                    joined_at=now,
                )
            )
        )

    # 5. Sample Pickup Proposal
    ddb_table.put_item(
        Item=pickup_repo._proposal_to_item(
            PickupProposal(
                pickup_proposal_id="seed-pprop-01",
                group_id="seed-grp-01",
                university_id=univ_id,
                proposer_id="demo-student-01",
                pickup_point_id="pkp-main-gate",
                location_name="University Main Gate Security Plaza",
                approximate_address="Main Campus Entry Gate, NH-16 Service Road",
                coordinates=Coordinates(latitude=20.1485, longitude=85.6712),
                approval_status=PickupApprovalStatus.PENDING,
                approvals=["demo-student-01"],
                rejections=[],
                final_confirmation_status=FinalConfirmationStatus.PENDING,
                version=1,
                created_at=now,
                updated_at=now,
            )
        )
    )

    # 6. Sample Trip Record
    trip_repo.save(
        TripRecord(
            trip_id="seed-trip-01",
            group_id="seed-grp-02",
            university_id=univ_id,
            participant_ids=["demo-student-07", "demo-student-08"],
            destination=TripDestination(
                destination_id="dest-air-bbi",
                destination_name="Biju Patnaik International Airport",
                destination_type=DestinationType.AIRPORT,
            ),
            confirmed_pickup_point=main_gate_summary,
            scheduled_departure=f"{past_trip_date}T09:00:00",
            departure_confirmation=TripConfirmationState(
                confirmed_by=["demo-student-07"], confirmed_at=now
            ),
            completion_confirmation=TripConfirmationState(
                confirmed_by=["demo-student-07", "demo-student-08"], confirmed_at=now
            ),
            trip_status=TripStatus.COMPLETED,
            created_at=now,
            completed_at=now,
            updated_at=now,
        )
    )

    # 7. Sample Safety Report
    report_repo.save(
        ReportRecord(
            report_id="seed-rep-01",
            university_id=univ_id,
            reporter_id="demo-student-08",
            group_id="seed-grp-02",
            trip_id="seed-trip-01",
            category=ReportCategory.UNSAFE_PICKUP_POINT,
            description="Street lighting near the outer service road shelter was dim during evening pickup.",
            report_status=ReportStatus.UNDER_REVIEW,
            submitted_at=now,
            updated_at=now,
            admin_notes="Forwarded to campus estate maintenance for lighting inspection.",
            reviewed_by="demo-admin-01",
        )
    )

    if cfg.effective_auth_mode == "mock":
        tokens = {
            u.user_id: create_mock_token(
                user_id=u.user_id,
                email=str(u.university_email),
                university_id=u.university_id,
                role=u.role,
                email_verified=True,
                full_name=u.full_name,
                settings=cfg,
            )
            for u in demo_users
        }
    else:
        tokens = {
            u.user_id: create_builtin_token(
                user_id=u.user_id,
                email=str(u.university_email),
                university_id=u.university_id,
                role=u.role,
                email_verified=True,
                full_name=u.full_name,
                settings=cfg,
            )
            for u in demo_users
        }
    return tokens


if __name__ == "__main__":
    generated_tokens = seed_all()
    print("Seeded SaathRide synthetic demonstration data successfully.")
    print("Sample local bearer tokens (local/dev only):")
    for uid in ("demo-student-01", "demo-student-02", "demo-staff-01", "demo-admin-01"):
        print(f"  {uid}: {generated_tokens[uid]}")

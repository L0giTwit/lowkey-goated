"""Term-Break Travel Board grouping, filtering, and privacy-safe presentation service."""

from collections import defaultdict
from datetime import date

from app.models.domain import Coordinates, TravelPost, UserProfile
from app.models.enums import DestinationType, PostStatus, TimeBucket, UserRole
from app.repositories.travel_post_repo import TravelPostRepository
from app.schemas.board import (
    BoardDestinationGroup,
    BoardTimeBucketGroup,
    BoardWindowSlot,
    TermBreakBoardResponse,
)
from app.schemas.travel_posts import PublicTravelPostSummary
from app.services.matching_service import MatchingService
from app.utils.exceptions import AuthorizationError
from app.utils.security import coarsen_coordinate

TIME_BUCKET_RANGES: list[tuple[TimeBucket, str, str, str]] = [
    (TimeBucket.EARLY_MORNING, "Early Morning (00:00 – 07:00)", "00:00", "07:00"),
    (TimeBucket.MORNING, "Morning (07:00 – 12:00)", "07:00", "12:00"),
    (TimeBucket.AFTERNOON, "Afternoon (12:00 – 17:00)", "12:00", "17:00"),
    (TimeBucket.EVENING, "Evening (17:00 – 21:00)", "17:00", "21:00"),
    (TimeBucket.NIGHT, "Night (21:00 – 24:00)", "21:00", "24:00"),
]


def classify_time_bucket(window_start: str) -> tuple[TimeBucket, str]:
    for bucket, label, start, end in TIME_BUCKET_RANGES:
        if start <= window_start < end:
            return bucket, label
    return TimeBucket.NIGHT, "Night (21:00 – 24:00)"


class BoardService:
    """Provides grouped Term-Break Travel Board views without DynamoDB table scans."""

    def __init__(
        self,
        *,
        post_repo: TravelPostRepository,
        matching_service: MatchingService,
    ) -> None:
        self.post_repo = post_repo
        self.matching_service = matching_service

    @staticmethod
    def _to_public_summary(post: TravelPost) -> PublicTravelPostSummary:
        return PublicTravelPostSummary(
            post_id=post.post_id,
            university_id=post.university_id,
            origin_area=post.origin_area,
            approximate_origin_coordinates=Coordinates(
                latitude=coarsen_coordinate(post.origin_coordinates.latitude),
                longitude=coarsen_coordinate(post.origin_coordinates.longitude),
            ),
            destination_type=post.destination_type,
            destination_name=post.destination_name,
            destination_id=post.destination_id,
            departure_date=post.departure_date,
            departure_window_start=post.departure_window_start,
            departure_window_end=post.departure_window_end,
            approximate_number_of_travellers=post.approximate_number_of_travellers,
            preferred_pickup_area=post.preferred_pickup_area,
            post_status=post.post_status,
            active_group_id=post.active_group_id,
        )

    def get_board(
        self,
        *,
        user: UserProfile,
        departure_date: str | None = None,
        destination_type: DestinationType | None = None,
        destination: str | None = None,
        departure_window: str | None = None,
        university_id: str | None = None,
        compatible_with_post_id: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> TermBreakBoardResponse:
        target_university = university_id or user.university_id
        if target_university != user.university_id and user.role != UserRole.ADMIN:
            raise AuthorizationError("Cannot view travel board for another university.")

        target_date = departure_date or date.today().isoformat()
        dest_types = (
            [destination_type]
            if destination_type is not None
            else [DestinationType.RAILWAY_STATION, DestinationType.AIRPORT]
        )

        # Query GSI2 (or GSI3 when destination_id exact) — zero table scans
        posts: list[TravelPost] = []
        for dt in dest_types:
            posts.extend(
                self.post_repo.query_board_posts(
                    university_id=target_university,
                    destination_type=dt,
                    departure_date=target_date,
                )
            )

        # Keep only active board-visible statuses
        posts = [p for p in posts if p.post_status in (PostStatus.PUBLISHED, PostStatus.GROUPED)]

        if destination:
            needle = destination.strip().lower()
            posts = [
                p
                for p in posts
                if needle in p.destination_id.lower() or needle in p.destination_name.lower()
            ]

        if departure_window:
            # Supports exact "06:00-07:30" or bucket name like "MORNING"
            raw = departure_window.strip().upper()
            if "-" in raw:
                w_start, w_end = raw.split("-", 1)
                posts = [
                    p
                    for p in posts
                    if not (p.departure_window_end <= w_start or p.departure_window_start >= w_end)
                ]
            else:
                posts = [
                    p for p in posts if classify_time_bucket(p.departure_window_start)[0].value == raw
                ]

        if compatible_with_post_id:
            match_res = self.matching_service.match_for_post(
                user=user,
                post_id=compatible_with_post_id,
                max_results=50,
            )
            compatible_ids = {m.post_id for m in match_res.matches}
            posts = [p for p in posts if p.post_id in compatible_ids]

        # Sort chronologically by departure time
        posts.sort(
            key=lambda p: (
                p.departure_date,
                p.destination_type.value,
                p.destination_name,
                p.departure_window_start,
                p.departure_window_end,
            )
        )

        total_posts = len(posts)
        start_idx = (page - 1) * limit
        end_idx = start_idx + limit
        paged_posts = posts[start_idx:end_idx]
        has_next = end_idx < total_posts

        # Group by (destination_id, destination_name, destination_type, departure_date)
        dest_map: dict[tuple[str, str, DestinationType, str], list[TravelPost]] = defaultdict(list)
        for p in paged_posts:
            dest_map[(p.destination_id, p.destination_name, p.destination_type, p.departure_date)].append(p)

        groups: list[BoardDestinationGroup] = []
        for (dest_id, dest_name, d_type, dep_date), dest_posts in dest_map.items():
            bucket_map: dict[TimeBucket, dict[tuple[str, str], list[PublicTravelPostSummary]]] = (
                defaultdict(lambda: defaultdict(list))
            )
            bucket_labels: dict[TimeBucket, str] = {}
            for p in dest_posts:
                bucket, label = classify_time_bucket(p.departure_window_start)
                bucket_labels[bucket] = label
                bucket_map[bucket][(p.departure_window_start, p.departure_window_end)].append(
                    self._to_public_summary(p)
                )

            ordered_buckets: list[BoardTimeBucketGroup] = []
            for bucket_enum, label, _, _ in TIME_BUCKET_RANGES:
                if bucket_enum not in bucket_map:
                    continue
                slots_dict = bucket_map[bucket_enum]
                slots = [
                    BoardWindowSlot(
                        start=w_start,
                        end=w_end,
                        post_count=len(slot_posts),
                        posts=slot_posts,
                    )
                    for (w_start, w_end), slot_posts in sorted(slots_dict.items())
                ]
                ordered_buckets.append(
                    BoardTimeBucketGroup(
                        bucket=bucket_enum,
                        label=label,
                        slots=slots,
                    )
                )

            groups.append(
                BoardDestinationGroup(
                    destination_id=dest_id,
                    destination_name=dest_name,
                    destination_type=d_type,
                    departure_date=dep_date,
                    total_posts=len(dest_posts),
                    time_buckets=ordered_buckets,
                )
            )

        return TermBreakBoardResponse(
            university_id=target_university,
            page=page,
            limit=limit,
            total_posts=total_posts,
            has_next=has_next,
            groups=groups,
        )

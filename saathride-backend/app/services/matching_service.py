"""Deterministic, explainable route-matching engine for SaathRide."""

from app.config import Settings
from app.models.domain import Coordinates, DepartureWindow, TravelPost, UserProfile
from app.models.enums import DestinationType, PostStatus
from app.repositories.pickup_repo import PickupRepository
from app.repositories.travel_post_repo import TravelPostRepository
from app.schemas.matching import (
    MatchCandidateResponse,
    MatchSearchRequest,
    MatchSearchResponse,
    ScoreBreakdown,
)
from app.services.routing_service import RoutingService
from app.utils.exceptions import ValidationError


def _to_minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def evaluate_departure_window_compatibility(
    *,
    start_a: str,
    end_a: str,
    start_b: str,
    end_b: str,
    max_gap_minutes: int,
) -> tuple[bool, int, float]:
    """Return (is_compatible, overlap_minutes, score_0_to_100)."""
    sa, ea = _to_minutes(start_a), _to_minutes(end_a)
    sb, eb = _to_minutes(start_b), _to_minutes(end_b)

    overlap_start = max(sa, sb)
    overlap_end = min(ea, eb)
    overlap_minutes = max(0, overlap_end - overlap_start)

    if overlap_minutes > 0:
        min_span = max(15, min(ea - sa, eb - sb))
        overlap_ratio = min(1.0, overlap_minutes / min_span)
        score = 70.0 + 30.0 * overlap_ratio
        return True, overlap_minutes, round(score, 2)

    gap = max(sb - ea, sa - eb)
    if gap > max_gap_minutes:
        return False, 0, 0.0

    # Nearby windows with small gap receive partial score
    score = max(0.0, 65.0 * (1.0 - (gap / max(1, max_gap_minutes))))
    return True, 0, round(score, 2)


class MatchingService:
    """Implements the 6-step deterministic route-matching algorithm."""

    def __init__(
        self,
        *,
        post_repo: TravelPostRepository,
        pickup_repo: PickupRepository,
        routing_service: RoutingService,
        settings: Settings,
    ) -> None:
        self.post_repo = post_repo
        self.pickup_repo = pickup_repo
        self.routing_service = routing_service
        self.settings = settings

    def match_for_post(
        self,
        *,
        user: UserProfile,
        post_id: str,
        max_results: int = 15,
        min_score: int | None = None,
    ) -> MatchSearchResponse:
        post = self.post_repo.require_by_id(post_id)
        if post.university_id != user.university_id:
            raise ValidationError("Cannot match posts outside your university.")
        return self.search_matches(
            user=user,
            origin_coordinates=post.origin_coordinates,
            destination_id=post.destination_id,
            destination_type=post.destination_type,
            destination_coordinates=post.destination_coordinates,
            departure_date=post.departure_date,
            window_start=post.departure_window_start,
            window_end=post.departure_window_end,
            exclude_post_id=post.post_id,
            query_post_id=post.post_id,
            max_results=max_results,
            min_score=min_score,
        )

    def search_from_request(self, user: UserProfile, req: MatchSearchRequest) -> MatchSearchResponse:
        if req.post_id:
            return self.match_for_post(
                user=user,
                post_id=req.post_id,
                max_results=req.max_results,
                min_score=req.min_score,
            )

        required_fields = (
            req.origin_coordinates,
            req.destination_id,
            req.destination_type,
            req.destination_coordinates,
            req.departure_date,
            req.departure_window_start,
            req.departure_window_end,
        )
        if any(f is None for f in required_fields):
            raise ValidationError(
                "Provide either post_id or full origin, destination, date, and departure window parameters."
            )
        if req.departure_window_end <= req.departure_window_start:  # type: ignore[operator]
            raise ValidationError("departure_window_end must be after departure_window_start.")

        return self.search_matches(
            user=user,
            origin_coordinates=req.origin_coordinates,  # type: ignore[arg-type]
            destination_id=req.destination_id,  # type: ignore[arg-type]
            destination_type=req.destination_type,  # type: ignore[arg-type]
            destination_coordinates=req.destination_coordinates,  # type: ignore[arg-type]
            departure_date=req.departure_date,  # type: ignore[arg-type]
            window_start=req.departure_window_start,  # type: ignore[arg-type]
            window_end=req.departure_window_end,  # type: ignore[arg-type]
            max_results=req.max_results,
            min_score=req.min_score,
        )

    def search_matches(
        self,
        *,
        user: UserProfile,
        origin_coordinates: Coordinates,
        destination_id: str,
        destination_type: DestinationType,
        destination_coordinates: Coordinates,
        departure_date: str,
        window_start: str,
        window_end: str,
        exclude_post_id: str | None = None,
        query_post_id: str | None = None,
        max_results: int = 15,
        min_score: int | None = None,
    ) -> MatchSearchResponse:
        # STEP 1: Candidate filtering via GSI3 (university + destination_id + departure_date)
        raw_candidates = self.post_repo.query_matching_candidates(
            university_id=user.university_id,
            destination_id=destination_id,
            departure_date=departure_date,
        )
        candidates: list[TravelPost] = [
            c
            for c in raw_candidates
            if c.post_id != exclude_post_id
            and c.creator_id != user.user_id
            and c.destination_type == destination_type
            and c.post_status in (PostStatus.PUBLISHED, PostStatus.GROUPED)
        ]

        if not candidates:
            return MatchSearchResponse(
                query_post_id=query_post_id,
                total_candidates_evaluated=0,
                matches=[],
            )

        # STEP 2: Calculate requester's road route once
        requester_route = self.routing_service.calculate_route(
            origin_coordinates, destination_coordinates
        )
        approved_pickups = self.pickup_repo.list_approved_points(
            user.university_id, active_only=True
        )

        threshold = min_score if min_score is not None else self.settings.min_match_score
        matches: list[MatchCandidateResponse] = []

        for candidate in candidates:
            # Check departure window compatibility first to avoid unnecessary routing calls
            time_ok, overlap_min, time_score = evaluate_departure_window_compatibility(
                start_a=window_start,
                end_a=window_end,
                start_b=candidate.departure_window_start,
                end_b=candidate.departure_window_end,
                max_gap_minutes=self.settings.max_departure_window_gap_minutes,
            )
            if not time_ok:
                continue

            # STEP 2 & 3: Candidate route calculation & corridor compatibility
            candidate_route = self.routing_service.calculate_route(
                candidate.origin_coordinates,
                candidate.destination_coordinates,
            )
            route_metrics = self.routing_service.evaluate_route_compatibility(
                origin_a=origin_coordinates,
                origin_b=candidate.origin_coordinates,
                destination=destination_coordinates,
                route_a=requester_route,
                route_b=candidate_route,
            )

            # Reject candidates with poor route compatibility / excessive detour
            if route_metrics.detour_ratio > self.settings.max_route_detour_ratio:
                continue
            if route_metrics.compatibility_score < 30.0:
                continue

            # STEP 4: Common pickup point identification via Route Matrix
            suggested_pickups = self.routing_service.rank_common_pickup_points(
                origin_a=origin_coordinates,
                origin_b=candidate.origin_coordinates,
                approved_points=approved_pickups,
            )
            if not suggested_pickups:
                continue

            best_pickup = suggested_pickups[0]
            pickup_score = best_pickup.accessibility_score

            # STEP 5: Configurable weighted score (default 40% route, 30% time, 30% pickup)
            final_score = round(
                self.settings.match_weight_route * route_metrics.compatibility_score
                + self.settings.match_weight_time * time_score
                + self.settings.match_weight_pickup * pickup_score
            )
            final_score = max(0, min(100, final_score))

            if final_score < threshold:
                continue

            # STEP 6: Explainable reasons
            reasons: list[str] = ["Same destination and compatible road corridor"]
            if overlap_min > 0:
                reasons.append(f"Overlapping departure window ({overlap_min} min overlap)")
            else:
                reasons.append("Nearby departure window within campus tolerance")
            reasons.append(
                f"Convenient common pickup at {best_pickup.name} "
                f"(~{best_pickup.estimated_walk_minutes_requester} min / "
                f"~{best_pickup.estimated_walk_minutes_candidate} min walk)"
            )

            matches.append(
                MatchCandidateResponse(
                    post_id=candidate.post_id,
                    university_id=candidate.university_id,
                    origin_area=candidate.origin_area,
                    match_score=final_score,
                    destination=candidate.destination_name,
                    destination_id=candidate.destination_id,
                    destination_type=candidate.destination_type,
                    departure_date=candidate.departure_date,
                    departure_window=DepartureWindow(
                        start=candidate.departure_window_start,
                        end=candidate.departure_window_end,
                    ),
                    approximate_number_of_travellers=candidate.approximate_number_of_travellers,
                    suggested_pickup_point=best_pickup,
                    alternative_pickup_points=suggested_pickups[1:3],
                    score_breakdown=ScoreBreakdown(
                        route_compatibility_score=route_metrics.compatibility_score,
                        departure_window_score=time_score,
                        pickup_accessibility_score=pickup_score,
                        route_similarity_method=route_metrics.method,
                        route_corridor_overlap_ratio=route_metrics.corridor_overlap_ratio,
                        detour_ratio=route_metrics.detour_ratio,
                        time_overlap_minutes=overlap_min,
                    ),
                    match_reasons=reasons,
                    active_group_id=candidate.active_group_id,
                )
            )

        matches.sort(key=lambda m: m.match_score, reverse=True)
        return MatchSearchResponse(
            query_post_id=query_post_id,
            total_candidates_evaluated=len(candidates),
            matches=matches[:max_results],
        )

"""Routing and corridor geometry analysis service backed by Amazon Location Service."""

from dataclasses import dataclass

from app.config import Settings
from app.integrations.location import LocationClient, RouteResult, haversine_km
from app.models.domain import ApprovedPickupPoint, Coordinates
from app.schemas.matching import SuggestedPickupPointInfo


@dataclass(frozen=True)
class RouteCompatibilityMetrics:
    compatibility_score: float  # 0 to 100
    corridor_overlap_ratio: float
    detour_ratio: float
    method: str  # MEASURED_GEOMETRY_CORRIDOR or HEURISTIC_FALLBACK


class RoutingService:
    """Calculates road routes, corridor similarity, and common pickup accessibility."""

    def __init__(self, location_client: LocationClient, settings: Settings) -> None:
        self.location_client = location_client
        self.settings = settings

    def calculate_route(self, origin: Coordinates, destination: Coordinates) -> RouteResult:
        return self.location_client.calculate_route(origin, destination, travel_mode="Car")

    @staticmethod
    def _sample_points(points: list[Coordinates], max_samples: int = 12) -> list[Coordinates]:
        if len(points) <= max_samples:
            return points
        step = (len(points) - 1) / (max_samples - 1)
        return [points[round(i * step)] for i in range(max_samples)]

    def evaluate_route_compatibility(
        self,
        *,
        origin_a: Coordinates,
        origin_b: Coordinates,
        destination: Coordinates,
        route_a: RouteResult,
        route_b: RouteResult,
    ) -> RouteCompatibilityMetrics:
        """Compute deterministic corridor overlap and joint detour ratio between two routes."""
        samples_a = self._sample_points(route_a.geometry_points)
        samples_b = self._sample_points(route_b.geometry_points)

        # Exclude the shared final destination point so overlap reflects the journey corridor
        corridor_a = samples_a[:-1] if len(samples_a) > 2 else samples_a
        corridor_b = samples_b[:-1] if len(samples_b) > 2 else samples_b

        corridor_threshold_km = 2.5
        within_corridor = 0
        for pt_a in corridor_a:
            min_dist = min(haversine_km(pt_a, pt_b) for pt_b in corridor_b)
            if min_dist <= corridor_threshold_km:
                within_corridor += 1

        overlap_ratio = within_corridor / max(1, len(corridor_a))

        # Joint detour ratio via route matrix between origins
        inter_matrix = self.location_client.calculate_route_matrix(
            origins=[origin_a, origin_b],
            destinations=[origin_a, origin_b],
            travel_mode="Car",
        )
        d_ab = inter_matrix[0][1].distance_km
        d_ba = inter_matrix[1][0].distance_km

        joint_option_1 = d_ab + route_b.distance_km
        joint_option_2 = d_ba + route_a.distance_km
        best_joint_km = min(joint_option_1, joint_option_2)
        baseline_solo_km = max(route_a.distance_km, route_b.distance_km, 0.5)
        detour_ratio = best_joint_km / baseline_solo_km

        # Score calculation:
        # - Detour component (60% of route score): 1.0 detour => 100; max_route_detour_ratio => 30; > max => steep penalty
        max_detour = self.settings.max_route_detour_ratio
        if detour_ratio <= 1.0:
            detour_score = 100.0
        elif detour_ratio <= max_detour:
            detour_score = 100.0 - ((detour_ratio - 1.0) / max(0.05, max_detour - 1.0)) * 60.0
        else:
            excess = detour_ratio - max_detour
            detour_score = max(0.0, 40.0 - excess * 80.0)

        # - Corridor overlap component (40% of route score)
        corridor_score = overlap_ratio * 100.0
        compatibility_score = round(0.60 * detour_score + 0.40 * corridor_score, 2)

        both_real_geometry = (
            route_a.source == "AMAZON_LOCATION"
            and route_b.source == "AMAZON_LOCATION"
            and len(route_a.geometry_points) >= 3
            and len(route_b.geometry_points) >= 3
        )
        method = "MEASURED_GEOMETRY_CORRIDOR" if both_real_geometry else "HEURISTIC_FALLBACK"

        return RouteCompatibilityMetrics(
            compatibility_score=max(0.0, min(100.0, compatibility_score)),
            corridor_overlap_ratio=round(overlap_ratio, 3),
            detour_ratio=round(detour_ratio, 3),
            method=method,
        )

    def rank_common_pickup_points(
        self,
        *,
        origin_a: Coordinates,
        origin_b: Coordinates,
        approved_points: list[ApprovedPickupPoint],
    ) -> list[SuggestedPickupPointInfo]:
        """Evaluate approved campus/public pickup points using route matrix accessibility."""
        if not approved_points:
            return []

        point_coords = [p.coordinates for p in approved_points]
        matrix = self.location_client.calculate_route_matrix(
            origins=[origin_a, origin_b],
            destinations=point_coords,
            travel_mode="Walking",
        )
        if len(matrix) < 2:
            return []

        suggestions: list[SuggestedPickupPointInfo] = []
        max_walk = float(self.settings.max_pickup_walk_minutes)
        max_dist = float(self.settings.max_pickup_distance_km)

        for idx, pt in enumerate(approved_points):
            cell_a = matrix[0][idx]
            cell_b = matrix[1][idx]

            if (
                cell_a.duration_minutes > max_walk
                or cell_b.duration_minutes > max_walk
                or cell_a.distance_km > max_dist
                or cell_b.distance_km > max_dist
            ):
                continue

            worst_walk = max(cell_a.duration_minutes, cell_b.duration_minutes)
            avg_walk = (cell_a.duration_minutes + cell_b.duration_minutes) / 2.0
            # Accessibility score rewards short average walk and low worst-case burden
            norm_worst = worst_walk / max(1.0, max_walk)
            norm_avg = avg_walk / max(1.0, max_walk)
            accessibility = max(0.0, min(100.0, 100.0 * (1.0 - (0.6 * norm_avg + 0.4 * norm_worst))))

            suggestions.append(
                SuggestedPickupPointInfo(
                    point_id=pt.point_id,
                    name=pt.name,
                    approximate_address=pt.approximate_address,
                    latitude=pt.coordinates.latitude,
                    longitude=pt.coordinates.longitude,
                    estimated_walk_minutes_requester=round(cell_a.duration_minutes, 1),
                    estimated_walk_minutes_candidate=round(cell_b.duration_minutes, 1),
                    estimated_distance_km_requester=round(cell_a.distance_km, 2),
                    estimated_distance_km_candidate=round(cell_b.distance_km, 2),
                    accessibility_score=round(accessibility, 2),
                )
            )

        suggestions.sort(key=lambda s: s.accessibility_score, reverse=True)
        return suggestions

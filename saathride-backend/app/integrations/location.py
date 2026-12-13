"""Amazon Location Service integration for road routing, route matrix, and place search.

Uses boto3 ``location`` client in AWS environments and requires explicit
``USE_MOCK_ROUTING=true`` (allowed only in ``local``/``test``) when offline.
"""

import math
from dataclasses import dataclass
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings, get_settings
from app.models.domain import Coordinates
from app.utils.exceptions import ExternalServiceError
from app.utils.logging import logger


@dataclass(frozen=True)
class RouteResult:
    """Calculated road route between origin and destination."""

    distance_km: float
    duration_minutes: float
    geometry_points: list[Coordinates]
    source: str  # "AMAZON_LOCATION" or "MOCK_ROUTING"


@dataclass(frozen=True)
class MatrixCell:
    """Travel distance and duration between one origin and one destination."""

    distance_km: float
    duration_minutes: float
    source: str


def haversine_km(a: Coordinates, b: Coordinates) -> float:
    """Great-circle distance between two coordinates in kilometres."""
    r = 6371.0
    lat1 = math.radians(a.latitude)
    lon1 = math.radians(a.longitude)
    lat2 = math.radians(b.latitude)
    lon2 = math.radians(b.longitude)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


class LocationClient:
    """Amazon Location Service wrapper with explicit local mock support."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = boto3.client("location", region_name=self.settings.aws_region)
        return self._client

    def calculate_route(
        self,
        origin: Coordinates,
        destination: Coordinates,
        travel_mode: str = "Car",
    ) -> RouteResult:
        """Calculate road route and geometry via Amazon Location Service."""
        if self.settings.use_mock_routing:
            if self.settings.environment not in ("local", "test"):
                raise ExternalServiceError("Mock routing is forbidden outside local/test.")
            return self._mock_calculate_route(origin, destination, travel_mode)

        try:
            resp = self._get_client().calculate_route(
                CalculatorName=self.settings.location_route_calculator,
                DeparturePosition=[origin.longitude, origin.latitude],
                DestinationPosition=[destination.longitude, destination.latitude],
                TravelMode=travel_mode,
                IncludeLegGeometry=True,
                DistanceUnit="Kilometers",
            )
            summary = resp["Summary"]
            distance_km = float(summary["Distance"])
            duration_min = float(summary["DurationSeconds"]) / 60.0
            geometry_points: list[Coordinates] = []
            for leg in resp.get("Legs", []):
                line = leg.get("Geometry", {}).get("LineString", [])
                for lon, lat in line:
                    geometry_points.append(Coordinates(latitude=float(lat), longitude=float(lon)))

            return RouteResult(
                distance_km=round(distance_km, 3),
                duration_minutes=round(duration_min, 2),
                geometry_points=geometry_points,
                source="AMAZON_LOCATION",
            )
        except (BotoCoreError, ClientError, KeyError) as exc:
            logger.error("Amazon Location calculate_route failed", extra={"error": str(exc)})
            raise ExternalServiceError("Failed to calculate route via Amazon Location Service.") from exc

    def calculate_route_matrix(
        self,
        origins: list[Coordinates],
        destinations: list[Coordinates],
        travel_mode: str = "Walking",
    ) -> list[list[MatrixCell]]:
        """Evaluate origin-to-destination travel matrix via Amazon Location Service."""
        if not origins or not destinations:
            return []

        if self.settings.use_mock_routing:
            if self.settings.environment not in ("local", "test"):
                raise ExternalServiceError("Mock routing is forbidden outside local/test.")
            return self._mock_calculate_matrix(origins, destinations, travel_mode)

        try:
            resp = self._get_client().calculate_route_matrix(
                CalculatorName=self.settings.location_route_calculator,
                DeparturePositions=[[o.longitude, o.latitude] for o in origins],
                DestinationPositions=[[d.longitude, d.latitude] for d in destinations],
                TravelMode=travel_mode,
                DistanceUnit="Kilometers",
            )
            matrix: list[list[MatrixCell]] = []
            for row in resp.get("RouteMatrix", []):
                row_cells: list[MatrixCell] = []
                for cell in row:
                    if "Error" in cell:
                        row_cells.append(
                            MatrixCell(distance_km=999.0, duration_minutes=999.0, source="AMAZON_LOCATION")
                        )
                    else:
                        row_cells.append(
                            MatrixCell(
                                distance_km=round(float(cell["Distance"]), 3),
                                duration_minutes=round(float(cell["DurationSeconds"]) / 60.0, 2),
                                source="AMAZON_LOCATION",
                            )
                        )
                matrix.append(row_cells)
            return matrix
        except (BotoCoreError, ClientError, KeyError) as exc:
            logger.error("Amazon Location calculate_route_matrix failed", extra={"error": str(exc)})
            raise ExternalServiceError(
                "Failed to calculate route matrix via Amazon Location Service."
            ) from exc

    def search_places(self, query: str, bias_position: Coordinates | None = None) -> list[dict[str, Any]]:
        """Search places via Amazon Location Service Place Index."""
        if self.settings.use_mock_routing:
            return []

        kwargs: dict[str, Any] = {
            "IndexName": self.settings.location_place_index,
            "Text": query,
            "MaxResults": 5,
        }
        if bias_position is not None:
            kwargs["BiasPosition"] = [bias_position.longitude, bias_position.latitude]

        try:
            resp = self._get_client().search_place_index_for_text(**kwargs)
            results = []
            for item in resp.get("Results", []):
                place = item.get("Place", {})
                point = place.get("Geometry", {}).get("Point", [0.0, 0.0])
                results.append(
                    {
                        "label": place.get("Label", ""),
                        "coordinates": {"latitude": float(point[1]), "longitude": float(point[0])},
                    }
                )
            return results
        except (BotoCoreError, ClientError) as exc:
            logger.error("Amazon Location search_places failed", extra={"error": str(exc)})
            raise ExternalServiceError("Place search failed.") from exc

    def _mock_calculate_route(
        self,
        origin: Coordinates,
        destination: Coordinates,
        travel_mode: str,
    ) -> RouteResult:
        """Deterministic road approximation for local development and tests only."""
        straight_km = haversine_km(origin, destination)
        circuity_factor = 1.24 if travel_mode == "Car" else 1.18
        road_km = max(0.1, straight_km * circuity_factor)
        speed_kmh = 34.0 if travel_mode == "Car" else 4.8
        duration_min = (road_km / speed_kmh) * 60.0

        steps = 12
        geometry_points = [
            Coordinates(
                latitude=origin.latitude + (destination.latitude - origin.latitude) * (i / steps),
                longitude=origin.longitude + (destination.longitude - origin.longitude) * (i / steps),
            )
            for i in range(steps + 1)
        ]

        return RouteResult(
            distance_km=round(road_km, 3),
            duration_minutes=round(duration_min, 2),
            geometry_points=geometry_points,
            source="MOCK_ROUTING",
        )

    def _mock_calculate_matrix(
        self,
        origins: list[Coordinates],
        destinations: list[Coordinates],
        travel_mode: str,
    ) -> list[list[MatrixCell]]:
        circuity_factor = 1.24 if travel_mode == "Car" else 1.18
        speed_kmh = 34.0 if travel_mode == "Car" else 4.8
        matrix: list[list[MatrixCell]] = []
        for orig in origins:
            row: list[MatrixCell] = []
            for dest in destinations:
                road_km = max(0.05, haversine_km(orig, dest) * circuity_factor)
                duration_min = (road_km / speed_kmh) * 60.0
                row.append(
                    MatrixCell(
                        distance_km=round(road_km, 3),
                        duration_minutes=round(duration_min, 2),
                        source="MOCK_ROUTING",
                    )
                )
            matrix.append(row)
        return matrix

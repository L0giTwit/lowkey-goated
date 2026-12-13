"""Digital trip records endpoints."""

from fastapi import APIRouter, Depends

from app.dependencies import ServiceContainer, get_container, get_verified_user
from app.models.domain import UserProfile
from app.schemas.trips import TripCancelRequest, TripResponse

router = APIRouter(prefix="/trips", tags=["Trips"])


@router.get("/my", response_model=list[TripResponse])
def list_my_trips(
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> list[TripResponse]:
    trips = container.trip_service.list_my_trips(user)
    return [TripResponse.model_validate(t.model_dump()) for t in trips]


@router.get("/{trip_id}", response_model=TripResponse)
def get_trip(
    trip_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> TripResponse:
    trip = container.trip_service.get_trip(user, trip_id)
    return TripResponse.model_validate(trip.model_dump())


@router.post("/{trip_id}/confirm-departure", response_model=TripResponse)
def confirm_trip_departure(
    trip_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> TripResponse:
    trip = container.trip_service.confirm_departure(user, trip_id)
    return TripResponse.model_validate(trip.model_dump())


@router.post("/{trip_id}/complete", response_model=TripResponse)
def complete_trip(
    trip_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> TripResponse:
    trip = container.trip_service.complete_trip(user, trip_id)
    return TripResponse.model_validate(trip.model_dump())


@router.post("/{trip_id}/cancel", response_model=TripResponse)
def cancel_trip(
    trip_id: str,
    req: TripCancelRequest | None = None,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> TripResponse:
    trip = container.trip_service.cancel_trip(user, trip_id)
    return TripResponse.model_validate(trip.model_dump())

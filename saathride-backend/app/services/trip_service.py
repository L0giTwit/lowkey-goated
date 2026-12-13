"""Digital trip record lifecycle service (history, departure, completion, cancellation)."""

from app.models.domain import TripConfirmationState, TripRecord, UserProfile
from app.models.enums import GroupStatus, PostStatus, TripStatus, UserRole
from app.repositories.group_repo import GroupRepository
from app.repositories.travel_post_repo import TravelPostRepository
from app.repositories.trip_repo import TripRepository
from app.services.notification_service import NotificationService
from app.utils.exceptions import AuthorizationError, ConflictError
from app.utils.security import utc_now_iso


class TripService:
    """Manages digital trip records without continuous GPS tracking."""

    def __init__(
        self,
        *,
        trip_repo: TripRepository,
        group_repo: GroupRepository,
        post_repo: TravelPostRepository,
        notification_service: NotificationService,
    ) -> None:
        self.trip_repo = trip_repo
        self.group_repo = group_repo
        self.post_repo = post_repo
        self.notification_service = notification_service

    def list_my_trips(self, user: UserProfile) -> list[TripRecord]:
        return self.trip_repo.list_user_trips(user.user_id)

    def get_trip(self, user: UserProfile, trip_id: str) -> TripRecord:
        trip = self.trip_repo.require_by_id(trip_id)
        if user.user_id not in trip.participant_ids and user.role != UserRole.ADMIN:
            raise AuthorizationError("Only trip participants or administrators can view this trip.")
        if user.role == UserRole.ADMIN and trip.university_id != user.university_id:
            raise AuthorizationError("University mismatch.")
        return trip

    def confirm_departure(self, user: UserProfile, trip_id: str) -> TripRecord:
        trip = self.trip_repo.require_by_id(trip_id)
        if user.user_id not in trip.participant_ids:
            raise AuthorizationError("Only trip participants can confirm departure.")
        if trip.trip_status in (TripStatus.COMPLETED, TripStatus.CANCELLED):
            raise ConflictError(f"Cannot confirm departure for {trip.trip_status.value} trip.")

        now = utc_now_iso()
        confirmed_by = list(trip.departure_confirmation.confirmed_by)
        if user.user_id not in confirmed_by:
            confirmed_by.append(user.user_id)

        updated = trip.model_copy(
            update={
                "departure_confirmation": TripConfirmationState(
                    confirmed_by=confirmed_by,
                    confirmed_at=trip.departure_confirmation.confirmed_at or now,
                ),
                "trip_status": TripStatus.DEPARTED,
                "updated_at": now,
            }
        )
        self.trip_repo.save(updated)
        self.notification_service.publish_group_update(
            group_id=trip.group_id,
            university_id=trip.university_id,
            event_type="TRIP_DEPARTED",
            payload={"trip_id": trip.trip_id, "confirmed_by": confirmed_by},
        )
        return updated

    def complete_trip(self, user: UserProfile, trip_id: str) -> TripRecord:
        trip = self.trip_repo.require_by_id(trip_id)
        if user.user_id not in trip.participant_ids:
            raise AuthorizationError("Only trip participants can confirm trip completion.")
        if trip.trip_status == TripStatus.CANCELLED:
            raise ConflictError("Cannot complete a cancelled trip.")

        now = utc_now_iso()
        confirmed_by = list(trip.completion_confirmation.confirmed_by)
        if user.user_id not in confirmed_by:
            confirmed_by.append(user.user_id)

        updated = trip.model_copy(
            update={
                "completion_confirmation": TripConfirmationState(
                    confirmed_by=confirmed_by,
                    confirmed_at=now,
                ),
                "trip_status": TripStatus.COMPLETED,
                "completed_at": now,
                "updated_at": now,
            }
        )
        self.trip_repo.save(updated)

        group = self.group_repo.get_group(trip.group_id)
        if group and group.group_status != GroupStatus.COMPLETED:
            self.group_repo.save_group(
                group.model_copy(update={"group_status": GroupStatus.COMPLETED, "updated_at": now})
            )
            for m in self.group_repo.list_members(group.group_id):
                if m.post_id:
                    post = self.post_repo.get_by_id(m.post_id)
                    if post:
                        self.post_repo.save(
                            post.model_copy(
                                update={"post_status": PostStatus.COMPLETED, "updated_at": now}
                            )
                        )

        self.notification_service.publish_group_update(
            group_id=trip.group_id,
            university_id=trip.university_id,
            event_type="TRIP_COMPLETED",
            payload={"trip_id": trip.trip_id, "completed_at": now},
        )
        return updated

    def cancel_trip(self, user: UserProfile, trip_id: str) -> TripRecord:
        trip = self.trip_repo.require_by_id(trip_id)
        group = self.group_repo.require_group(trip.group_id)

        if (
            group.organiser_id != user.user_id
            and user.user_id not in trip.participant_ids
            and user.role != UserRole.ADMIN
        ):
            raise AuthorizationError("Only participants or administrators can cancel this trip.")
        if trip.trip_status in (TripStatus.DEPARTED, TripStatus.COMPLETED):
            raise ConflictError(f"Cannot cancel a trip that is already {trip.trip_status.value}.")
        if trip.trip_status == TripStatus.CANCELLED:
            return trip

        now = utc_now_iso()
        cancelled = trip.model_copy(update={"trip_status": TripStatus.CANCELLED, "updated_at": now})
        self.trip_repo.save(cancelled)

        # Cancel EventBridge reminders & group
        self.notification_service.cancel_departure_reminders(group.group_id)
        if group.group_status != GroupStatus.CANCELLED:
            members = self.group_repo.list_members(group.group_id)
            self.group_repo.cancel_group_tx(group=group, members=members)

        self.notification_service.emit_email_notification(
            university_id=trip.university_id,
            recipient_user_ids=trip.participant_ids,
            group_id=trip.group_id,
            event_type="TRIP_CANCELLED",
            subject=f"SaathRide: Trip {trip.trip_id} cancelled",
            body=f"Scheduled shared trip to {trip.destination.destination_name} has been cancelled.",
        )
        return cancelled

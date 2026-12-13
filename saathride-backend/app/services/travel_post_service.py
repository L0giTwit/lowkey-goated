"""Travel post lifecycle management service."""

from datetime import date

from app.models.domain import TravelPost, UserProfile
from app.models.enums import PostStatus
from app.repositories.travel_post_repo import TravelPostRepository
from app.schemas.travel_posts import TravelPostCreateRequest, TravelPostUpdateRequest
from app.services.notification_service import NotificationService
from app.utils.exceptions import AuthorizationError, ConflictError, ValidationError
from app.utils.security import coarsen_coordinate, generate_id, utc_now_iso


class TravelPostService:
    """Handles creation, editing, publishing, cancellation, and retrieval of travel posts."""

    def __init__(
        self,
        post_repo: TravelPostRepository,
        notification_service: NotificationService,
    ) -> None:
        self.post_repo = post_repo
        self.notification_service = notification_service

    def create_post(self, user: UserProfile, req: TravelPostCreateRequest) -> TravelPost:
        if req.departure_date < date.today():
            raise ValidationError("departure_date cannot be in the past.")

        now = utc_now_iso()
        status = PostStatus.PUBLISHED if req.publish_immediately else PostStatus.DRAFT
        post = TravelPost(
            post_id=generate_id("post"),
            creator_id=user.user_id,
            university_id=user.university_id,
            origin_area=req.origin_area.strip(),
            origin_coordinates=req.origin_coordinates,
            destination_type=req.destination_type,
            destination_name=req.destination_name.strip(),
            destination_id=req.destination_id.strip(),
            destination_coordinates=req.destination_coordinates,
            departure_date=req.departure_date.isoformat(),
            departure_window_start=req.departure_window_start,
            departure_window_end=req.departure_window_end,
            approximate_number_of_travellers=req.approximate_number_of_travellers,
            preferred_pickup_area=req.preferred_pickup_area.strip(),
            optional_notes=req.optional_notes.strip() if req.optional_notes else None,
            post_status=status,
            created_at=now,
            updated_at=now,
        )
        self.post_repo.create(post)

        if status == PostStatus.PUBLISHED:
            self.notification_service.emit_email_notification(
                university_id=user.university_id,
                recipient_user_ids=[user.user_id],
                event_type="TRAVEL_POST_PUBLISHED",
                subject=f"SaathRide: Travel post published for {post.destination_name}",
                body=(
                    f"Your travel post to {post.destination_name} on {post.departure_date} "
                    f"({post.departure_window_start}-{post.departure_window_end}) is now live."
                ),
            )
            self.notification_service.publish_board_update(
                university_id=post.university_id,
                event_type="POST_PUBLISHED",
                destination_id=post.destination_id,
                departure_date=post.departure_date,
                payload={
                    "post_id": post.post_id,
                    "origin_area": post.origin_area,
                    "approximate_latitude": coarsen_coordinate(post.origin_coordinates.latitude),
                    "approximate_longitude": coarsen_coordinate(post.origin_coordinates.longitude),
                    "departure_window_start": post.departure_window_start,
                    "departure_window_end": post.departure_window_end,
                    "destination_type": post.destination_type.value,
                    "destination_name": post.destination_name,
                },
            )
        return post

    def list_my_posts(self, user: UserProfile) -> list[TravelPost]:
        return self.post_repo.list_by_creator(user.user_id)

    def get_post(self, user: UserProfile, post_id: str) -> TravelPost:
        post = self.post_repo.require_by_id(post_id)
        if post.university_id != user.university_id:
            raise AuthorizationError("Cannot access travel posts from another university.")
        return post

    def update_post(
        self,
        user: UserProfile,
        post_id: str,
        req: TravelPostUpdateRequest,
    ) -> TravelPost:
        post = self.post_repo.require_by_id(post_id)
        if post.creator_id != user.user_id:
            raise AuthorizationError("Only the creator can edit this travel post.")
        if post.post_status in (
            PostStatus.CONFIRMED,
            PostStatus.COMPLETED,
            PostStatus.CANCELLED,
            PostStatus.EXPIRED,
        ):
            raise ConflictError(f"Cannot edit a travel post with status {post.post_status.value}.")

        updates = req.model_dump(exclude_unset=True)
        if post.post_status == PostStatus.GROUPED:
            restricted = {"destination_id", "destination_type", "departure_date", "post_status"}
            if restricted.intersection(updates.keys()):
                raise ConflictError(
                    "Cannot change destination, departure date, or status while post is in an active group."
                )

        if "departure_date" in updates and updates["departure_date"] is not None:
            if updates["departure_date"] < date.today():
                raise ValidationError("departure_date cannot be in the past.")
            updates["departure_date"] = updates["departure_date"].isoformat()

        new_start = updates.get("departure_window_start", post.departure_window_start)
        new_end = updates.get("departure_window_end", post.departure_window_end)
        if new_end <= new_start:
            raise ValidationError("departure_window_end must be after departure_window_start.")

        if "post_status" in updates and updates["post_status"] is not None:
            target_status = updates["post_status"]
            if post.post_status == PostStatus.DRAFT and target_status == PostStatus.PUBLISHED:
                pass
            elif target_status != post.post_status:
                raise ValidationError(
                    f"Unsupported direct post status transition from {post.post_status.value} to {target_status.value}."
                )

        updates["updated_at"] = utc_now_iso()
        updated = post.model_copy(update=updates)
        self.post_repo.save(updated)

        if updated.post_status == PostStatus.PUBLISHED:
            self.notification_service.publish_board_update(
                university_id=updated.university_id,
                event_type="POST_UPDATED",
                destination_id=updated.destination_id,
                departure_date=updated.departure_date,
                payload={
                    "post_id": updated.post_id,
                    "departure_window_start": updated.departure_window_start,
                    "departure_window_end": updated.departure_window_end,
                },
            )
        return updated

    def cancel_post(self, user: UserProfile, post_id: str) -> TravelPost:
        post = self.post_repo.require_by_id(post_id)
        if post.creator_id != user.user_id:
            raise AuthorizationError("Only the creator can cancel this travel post.")
        if post.post_status in (PostStatus.COMPLETED, PostStatus.CANCELLED):
            raise ConflictError(f"Travel post is already {post.post_status.value}.")
        if post.active_group_id:
            raise ConflictError(
                "Leave or cancel the associated ride group before cancelling this travel post."
            )

        updated = post.model_copy(
            update={"post_status": PostStatus.CANCELLED, "updated_at": utc_now_iso()}
        )
        self.post_repo.save(updated)
        self.notification_service.publish_board_update(
            university_id=updated.university_id,
            event_type="POST_CANCELLED",
            destination_id=updated.destination_id,
            departure_date=updated.departure_date,
            payload={"post_id": updated.post_id},
        )
        return updated

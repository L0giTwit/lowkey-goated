"""Shared ride group management service."""

from app.models.domain import (
    DepartureWindow,
    GroupMembership,
    JoinRequest,
    PickupPointSummary,
    RideGroup,
    UserProfile,
)
from app.models.enums import GroupStatus, JoinRequestStatus, PostStatus, UserRole
from app.repositories.group_repo import GroupRepository
from app.repositories.pickup_repo import PickupRepository
from app.repositories.travel_post_repo import TravelPostRepository
from app.repositories.user_repo import UserRepository
from app.schemas.groups import GroupCreateRequest, GroupJoinRequestCreate, GroupMemberInfo
from app.services.notification_service import NotificationService
from app.utils.exceptions import AuthorizationError, ConflictError, ValidationError
from app.utils.security import generate_id, utc_now_iso


class GroupService:
    """Manages shared passenger groups, join requests, and membership rules."""

    def __init__(
        self,
        *,
        group_repo: GroupRepository,
        post_repo: TravelPostRepository,
        pickup_repo: PickupRepository,
        user_repo: UserRepository,
        notification_service: NotificationService,
    ) -> None:
        self.group_repo = group_repo
        self.post_repo = post_repo
        self.pickup_repo = pickup_repo
        self.user_repo = user_repo
        self.notification_service = notification_service

    def create_group(self, user: UserProfile, req: GroupCreateRequest) -> RideGroup:
        post = self.post_repo.require_by_id(req.post_id)
        if post.creator_id != user.user_id:
            raise AuthorizationError("You can only form a group from your own travel post.")
        if post.university_id != user.university_id:
            raise AuthorizationError("University mismatch.")
        if post.post_status != PostStatus.PUBLISHED or post.active_group_id:
            raise ConflictError("Travel post must be PUBLISHED and not assigned to another group.")

        proposed_points: list[PickupPointSummary] = []
        for pt_id in req.proposed_pickup_point_ids:
            pt = self.pickup_repo.get_approved_point(pt_id)
            if pt and pt.university_id == user.university_id and pt.is_active:
                proposed_points.append(
                    PickupPointSummary(
                        point_id=pt.point_id,
                        name=pt.name,
                        approximate_address=pt.approximate_address,
                        coordinates=pt.coordinates,
                    )
                )

        now = utc_now_iso()
        group_id = generate_id("grp")
        group = RideGroup(
            group_id=group_id,
            university_id=user.university_id,
            organiser_id=user.user_id,
            destination_id=post.destination_id,
            destination_name=post.destination_name,
            destination_type=post.destination_type,
            destination_coordinates=post.destination_coordinates,
            departure_date=post.departure_date,
            departure_window=DepartureWindow(
                start=post.departure_window_start,
                end=post.departure_window_end,
            ),
            member_ids=[user.user_id],
            member_count=1,
            preferred_group_size=req.preferred_group_size,
            proposed_pickup_points=proposed_points,
            confirmed_pickup_point=None,
            group_status=GroupStatus.FORMING,
            created_at=now,
            updated_at=now,
        )
        membership = GroupMembership(
            group_id=group_id,
            user_id=user.user_id,
            university_id=user.university_id,
            post_id=post.post_id,
            role="ORGANISER",
            joined_at=now,
        )

        self.group_repo.create_group_with_organiser_tx(
            group=group,
            membership=membership,
            post_id=post.post_id,
        )
        self.notification_service.publish_board_update(
            university_id=group.university_id,
            event_type="GROUP_CREATED",
            destination_id=group.destination_id,
            departure_date=group.departure_date,
            payload={"group_id": group.group_id, "post_id": post.post_id},
        )
        return group

    def get_group(self, user: UserProfile, group_id: str) -> RideGroup:
        group = self.group_repo.require_group(group_id)
        if group.university_id != user.university_id and user.role != UserRole.ADMIN:
            raise AuthorizationError("Cannot access groups from another university.")
        return group

    def list_my_groups(self, user: UserProfile) -> list[RideGroup]:
        return self.group_repo.list_user_groups(user.user_id)

    def get_group_members(self, user: UserProfile, group_id: str) -> list[GroupMemberInfo]:
        group = self.get_group(user, group_id)
        if user.user_id not in group.member_ids and user.role != UserRole.ADMIN:
            raise AuthorizationError("Only group members can view full member roster.")
        members = self.group_repo.list_members(group_id)
        result: list[GroupMemberInfo] = []
        for m in members:
            profile = self.user_repo.get_by_id(m.user_id)
            result.append(
                GroupMemberInfo(
                    user_id=m.user_id,
                    full_name=profile.full_name if profile else "Campus Member",
                    role=m.role,
                    campus_affiliation=profile.campus_affiliation if profile else None,
                    joined_at=m.joined_at,
                )
            )
        return result

    def request_to_join(
        self,
        user: UserProfile,
        group_id: str,
        req: GroupJoinRequestCreate,
    ) -> JoinRequest:
        group = self.group_repo.require_group(group_id)
        if group.university_id != user.university_id:
            raise AuthorizationError("Cannot join groups outside your university.")
        if group.group_status not in (
            GroupStatus.FORMING,
            GroupStatus.AWAITING_PICKUP_CONFIRMATION,
        ):
            raise ConflictError(
                f"Cannot join group with status {group.group_status.value}."
            )
        if user.user_id in group.member_ids:
            raise ConflictError("You are already a member of this group.")
        if group.member_count >= group.preferred_group_size:
            raise ConflictError("Group has already reached its preferred size.")

        existing_requests = self.group_repo.list_group_join_requests(group_id)
        for existing in existing_requests:
            if (
                existing.requester_id == user.user_id
                and existing.status == JoinRequestStatus.PENDING
            ):
                raise ConflictError("You already have a pending join request for this group.")

        if req.post_id:
            post = self.post_repo.require_by_id(req.post_id)
            if post.creator_id != user.user_id:
                raise AuthorizationError("Referenced travel post does not belong to you.")
            if post.post_status != PostStatus.PUBLISHED or post.active_group_id:
                raise ConflictError("Referenced travel post is already grouped or unavailable.")
            if (
                post.destination_id != group.destination_id
                or post.departure_date != group.departure_date
            ):
                raise ValidationError(
                    "Travel post destination and departure date must match the group."
                )

        now = utc_now_iso()
        join_req = JoinRequest(
            request_id=generate_id("jreq"),
            group_id=group_id,
            university_id=group.university_id,
            requester_id=user.user_id,
            post_id=req.post_id,
            message=req.message.strip() if req.message else None,
            status=JoinRequestStatus.PENDING,
            created_at=now,
            updated_at=now,
        )
        self.group_repo.create_join_request(join_req)

        self.notification_service.emit_email_notification(
            university_id=group.university_id,
            recipient_user_ids=[group.organiser_id],
            group_id=group.group_id,
            event_type="JOIN_REQUEST_RECEIVED",
            subject=f"SaathRide: New join request for {group.destination_name}",
            body=f"{user.full_name} requested to join your shared ride group for {group.departure_date}.",
        )
        self.notification_service.publish_group_update(
            group_id=group.group_id,
            university_id=group.university_id,
            event_type="JOIN_REQUEST_CREATED",
            payload={"request_id": join_req.request_id, "requester_id": user.user_id},
        )
        return join_req

    def list_my_join_requests(self, user: UserProfile) -> list[JoinRequest]:
        return self.group_repo.list_user_join_requests(user.user_id)

    def list_group_join_requests(self, user: UserProfile, group_id: str) -> list[JoinRequest]:
        group = self.get_group(user, group_id)
        if group.organiser_id != user.user_id and user.role != UserRole.ADMIN:
            raise AuthorizationError("Only the group organiser can view group join requests.")
        return self.group_repo.list_group_join_requests(group_id)

    def accept_join_request(self, user: UserProfile, request_id: str) -> RideGroup:
        join_req = self.group_repo.require_join_request(request_id)
        group = self.group_repo.require_group(join_req.group_id)

        if group.organiser_id != user.user_id and user.role != UserRole.ADMIN:
            raise AuthorizationError("Only the group organiser can accept join requests.")
        if join_req.status != JoinRequestStatus.PENDING:
            raise ConflictError("Join request has already been processed.")
        if group.group_status not in (
            GroupStatus.FORMING,
            GroupStatus.AWAITING_PICKUP_CONFIRMATION,
        ):
            raise ConflictError(f"Cannot add members when group is {group.group_status.value}.")
        if join_req.requester_id in group.member_ids:
            raise ConflictError("User is already a member of this group.")
        if group.member_count >= group.preferred_group_size:
            raise ConflictError("Group has reached its preferred group size limit.")

        membership = GroupMembership(
            group_id=group.group_id,
            user_id=join_req.requester_id,
            university_id=group.university_id,
            post_id=join_req.post_id,
            role="MEMBER",
            joined_at=utc_now_iso(),
        )
        updated_group = self.group_repo.accept_join_request_tx(
            group=group,
            join_request=join_req,
            membership=membership,
        )

        self.notification_service.emit_email_notification(
            university_id=group.university_id,
            recipient_user_ids=[join_req.requester_id],
            group_id=group.group_id,
            event_type="JOIN_REQUEST_ACCEPTED",
            subject=f"SaathRide: You were added to the ride group for {group.destination_name}",
            body=f"Your request to join group {group.group_id} on {group.departure_date} was accepted.",
        )
        self.notification_service.publish_group_update(
            group_id=group.group_id,
            university_id=group.university_id,
            event_type="MEMBER_JOINED",
            payload={
                "user_id": join_req.requester_id,
                "member_count": updated_group.member_count,
            },
        )
        return updated_group

    def reject_join_request(self, user: UserProfile, request_id: str) -> JoinRequest:
        join_req = self.group_repo.require_join_request(request_id)
        group = self.group_repo.require_group(join_req.group_id)

        if group.organiser_id != user.user_id and user.role != UserRole.ADMIN:
            raise AuthorizationError("Only the group organiser can reject join requests.")
        updated = self.group_repo.reject_join_request(join_req)

        self.notification_service.emit_email_notification(
            university_id=group.university_id,
            recipient_user_ids=[join_req.requester_id],
            group_id=group.group_id,
            event_type="JOIN_REQUEST_REJECTED",
            subject=f"SaathRide: Update on your join request for {group.destination_name}",
            body=f"Your request to join group {group.group_id} was not accepted.",
        )
        return updated

    def leave_group(self, user: UserProfile, group_id: str) -> RideGroup:
        group = self.group_repo.require_group(group_id)
        if user.user_id not in group.member_ids:
            raise AuthorizationError("You are not a member of this group.")
        if group.group_status in (GroupStatus.COMPLETED, GroupStatus.CANCELLED):
            raise ConflictError(f"Cannot leave a group with status {group.group_status.value}.")

        if group.organiser_id == user.user_id:
            if group.member_count > 1:
                raise ConflictError(
                    "Organiser cannot leave while other members remain; cancel the group instead."
                )
            return self.cancel_group(user, group_id)

        membership = self.group_repo.get_membership(group_id, user.user_id)
        if membership is None:
            raise ConflictError("Membership record missing.")

        updated_group = self.group_repo.leave_group_tx(
            group=group,
            user_id=user.user_id,
            membership=membership,
        )
        self.notification_service.publish_group_update(
            group_id=group.group_id,
            university_id=group.university_id,
            event_type="MEMBER_LEFT",
            payload={"user_id": user.user_id, "member_count": updated_group.member_count},
        )
        return updated_group

    def cancel_group(self, user: UserProfile, group_id: str) -> RideGroup:
        group = self.group_repo.require_group(group_id)
        if group.organiser_id != user.user_id and user.role != UserRole.ADMIN:
            raise AuthorizationError("Only the group organiser or admin can cancel the group.")
        if group.group_status in (GroupStatus.COMPLETED, GroupStatus.CANCELLED):
            raise ConflictError(f"Group is already {group.group_status.value}.")

        members = self.group_repo.list_members(group_id)
        cancelled = self.group_repo.cancel_group_tx(group=group, members=members)

        self.notification_service.cancel_departure_reminders(group.group_id)
        other_members = [m for m in group.member_ids if m != user.user_id]
        if other_members:
            self.notification_service.emit_email_notification(
                university_id=group.university_id,
                recipient_user_ids=other_members,
                group_id=group.group_id,
                event_type="GROUP_CANCELLED",
                subject=f"SaathRide: Ride group for {group.destination_name} cancelled",
                body=f"Group {group.group_id} scheduled for {group.departure_date} has been cancelled.",
            )
        self.notification_service.publish_group_update(
            group_id=group.group_id,
            university_id=group.university_id,
            event_type="GROUP_CANCELLED",
            payload={"group_id": group.group_id, "group_status": GroupStatus.CANCELLED.value},
        )
        return cancelled

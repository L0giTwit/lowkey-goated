"""Pickup point recommendation, proposal, voting, and confirmation service."""

from app.config import Settings
from app.models.domain import (
    ApprovedPickupPoint,
    PickupPointSummary,
    PickupProposal,
    RideGroup,
    TripDestination,
    TripRecord,
    UserProfile,
)
from app.models.enums import (
    FinalConfirmationStatus,
    GroupStatus,
    PickupApprovalStatus,
    PostStatus,
    TripStatus,
    UserRole,
)
from app.repositories.group_repo import GroupRepository
from app.repositories.pickup_repo import PickupRepository
from app.repositories.travel_post_repo import TravelPostRepository
from app.repositories.trip_repo import TripRepository
from app.schemas.pickups import (
    AdminPickupPointCreateRequest,
    AdminPickupPointUpdateRequest,
    PickupProposalCreateRequest,
    PickupProposalVoteRequest,
)
from app.services.notification_service import NotificationService
from app.utils.exceptions import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.utils.security import generate_id, utc_now_iso

_PRIVATE_ADDRESS_KEYWORDS = (
    "flat no",
    "apartment",
    "apt ",
    "house no",
    "door no",
    "villa ",
    "bungalow",
    "home address",
)


class PickupService:
    """Manages approved public pickup locations and group pickup confirmation workflow."""

    def __init__(
        self,
        *,
        pickup_repo: PickupRepository,
        group_repo: GroupRepository,
        post_repo: TravelPostRepository,
        trip_repo: TripRepository,
        notification_service: NotificationService,
        settings: Settings,
    ) -> None:
        self.pickup_repo = pickup_repo
        self.group_repo = group_repo
        self.post_repo = post_repo
        self.trip_repo = trip_repo
        self.notification_service = notification_service
        self.settings = settings

    def list_approved_points(self, user: UserProfile) -> list[ApprovedPickupPoint]:
        return self.pickup_repo.list_approved_points(user.university_id, active_only=True)

    def create_approved_point(
        self, admin: UserProfile, req: AdminPickupPointCreateRequest
    ) -> ApprovedPickupPoint:
        if admin.role != UserRole.ADMIN:
            raise AuthorizationError("Administrator role required.")
        now = utc_now_iso()
        point = ApprovedPickupPoint(
            point_id=generate_id("pkp"),
            university_id=req.university_id or admin.university_id,
            name=req.name.strip(),
            approximate_address=req.approximate_address.strip(),
            coordinates=req.coordinates,
            category=req.category,
            is_active=True,
            created_by=admin.user_id,
            created_at=now,
            updated_at=now,
        )
        return self.pickup_repo.save_approved_point(point)

    def update_approved_point(
        self,
        admin: UserProfile,
        point_id: str,
        req: AdminPickupPointUpdateRequest,
    ) -> ApprovedPickupPoint:
        if admin.role != UserRole.ADMIN:
            raise AuthorizationError("Administrator role required.")
        point = self.pickup_repo.get_approved_point(point_id)
        if point is None:
            raise NotFoundError("Pickup point not found.")
        updates = req.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now_iso()
        updated = point.model_copy(update=updates)
        return self.pickup_repo.save_approved_point(updated)

    @staticmethod
    def _validate_public_location_text(name: str, approx_address: str) -> None:
        combined = f"{name} {approx_address}".lower()
        for kw in _PRIVATE_ADDRESS_KEYWORDS:
            if kw in combined:
                raise ValidationError(
                    "Personal residential addresses are not permitted as pickup points; use an approved public landmark."
                )

    def _compute_approval_state(
        self, approvals: list[str], rejections: list[str], member_count: int
    ) -> PickupApprovalStatus:
        if self.settings.pickup_confirmation_policy == "UNANIMOUS":
            if rejections:
                return PickupApprovalStatus.REJECTED
            if len(approvals) >= max(1, member_count):
                return PickupApprovalStatus.APPROVED
            return PickupApprovalStatus.PENDING

        # MAJORITY policy
        majority_needed = (member_count // 2) + 1
        if len(approvals) >= majority_needed:
            return PickupApprovalStatus.APPROVED
        if len(rejections) > member_count - majority_needed:
            return PickupApprovalStatus.REJECTED
        return PickupApprovalStatus.PENDING

    def propose_pickup(
        self,
        user: UserProfile,
        group_id: str,
        req: PickupProposalCreateRequest,
    ) -> PickupProposal:
        group = self.group_repo.require_group(group_id)
        if user.user_id not in group.member_ids:
            raise AuthorizationError("Only group members can propose pickup points.")
        if group.group_status not in (
            GroupStatus.FORMING,
            GroupStatus.AWAITING_PICKUP_CONFIRMATION,
        ):
            raise ConflictError(
                f"Cannot propose pickup points when group status is {group.group_status.value}."
            )

        if req.pickup_point_id:
            pt = self.pickup_repo.get_approved_point(req.pickup_point_id)
            if pt is None or not pt.is_active or pt.university_id != group.university_id:
                raise ValidationError("Selected approved pickup point is invalid or inactive.")
            location_name = pt.name
            approx_address = pt.approximate_address
            coords = pt.coordinates
            point_id: str | None = pt.point_id
        else:
            if not req.location_name or not req.approximate_address or not req.coordinates:
                raise ValidationError(
                    "Provide either pickup_point_id or public location_name, approximate_address, and coordinates."
                )
            self._validate_public_location_text(req.location_name, req.approximate_address)
            location_name = req.location_name.strip()
            approx_address = req.approximate_address.strip()
            coords = req.coordinates
            point_id = None

        now = utc_now_iso()
        approvals = [user.user_id]
        approval_status = self._compute_approval_state(approvals, [], group.member_count)

        proposal = PickupProposal(
            pickup_proposal_id=generate_id("pprop"),
            group_id=group_id,
            university_id=group.university_id,
            proposer_id=user.user_id,
            pickup_point_id=point_id,
            location_name=location_name,
            approximate_address=approx_address,
            coordinates=coords,
            approval_status=approval_status,
            approvals=approvals,
            rejections=[],
            final_confirmation_status=FinalConfirmationStatus.PENDING,
            version=1,
            created_at=now,
            updated_at=now,
        )
        self.pickup_repo.create_proposal(proposal)

        # Move group into AWAITING_PICKUP_CONFIRMATION and append proposed summary
        summaries = list(group.proposed_pickup_points)
        summaries.append(
            PickupPointSummary(
                point_id=point_id,
                name=location_name,
                approximate_address=approx_address,
                coordinates=coords,
            )
        )
        updated_group = group.model_copy(
            update={
                "group_status": GroupStatus.AWAITING_PICKUP_CONFIRMATION,
                "proposed_pickup_points": summaries,
                "updated_at": now,
            }
        )
        self.group_repo.save_group(updated_group)

        other_members = [m for m in group.member_ids if m != user.user_id]
        if other_members:
            self.notification_service.emit_email_notification(
                university_id=group.university_id,
                recipient_user_ids=other_members,
                group_id=group.group_id,
                event_type="PICKUP_PROPOSED",
                subject=f"SaathRide: Pickup point proposed for {group.destination_name}",
                body=f"{user.full_name} proposed '{location_name}' ({approx_address}). Please review and vote.",
            )
        self.notification_service.publish_group_update(
            group_id=group.group_id,
            university_id=group.university_id,
            event_type="PICKUP_PROPOSED",
            payload={
                "pickup_proposal_id": proposal.pickup_proposal_id,
                "location_name": proposal.location_name,
                "approval_status": proposal.approval_status.value,
            },
        )
        return proposal

    def list_proposals(self, user: UserProfile, group_id: str) -> list[PickupProposal]:
        group = self.group_repo.require_group(group_id)
        if user.user_id not in group.member_ids and user.role != UserRole.ADMIN:
            raise AuthorizationError("Only group members can view pickup proposals.")
        return self.pickup_repo.list_group_proposals(group_id)

    def vote_on_proposal(
        self,
        user: UserProfile,
        group_id: str,
        proposal_id: str,
        req: PickupProposalVoteRequest,
    ) -> PickupProposal:
        group = self.group_repo.require_group(group_id)
        if user.user_id not in group.member_ids:
            raise AuthorizationError("Only group members can vote on pickup proposals.")
        if group.group_status not in (
            GroupStatus.FORMING,
            GroupStatus.AWAITING_PICKUP_CONFIRMATION,
        ):
            raise ConflictError("Pickup voting is closed for this group.")

        proposal = self.pickup_repo.require_proposal(group_id, proposal_id)
        if proposal.final_confirmation_status == FinalConfirmationStatus.CONFIRMED:
            raise ConflictError("This pickup proposal is already finalised.")

        approvals = [u for u in proposal.approvals if u != user.user_id]
        rejections = [u for u in proposal.rejections if u != user.user_id]
        if req.vote == "APPROVE":
            approvals.append(user.user_id)
        else:
            rejections.append(user.user_id)

        new_status = self._compute_approval_state(approvals, rejections, group.member_count)
        updated = proposal.model_copy(
            update={
                "approvals": approvals,
                "rejections": rejections,
                "approval_status": new_status,
                "version": proposal.version + 1,
                "updated_at": utc_now_iso(),
            }
        )
        self.pickup_repo.save_proposal_optimistic(updated, proposal.version)

        self.notification_service.publish_group_update(
            group_id=group.group_id,
            university_id=group.university_id,
            event_type="PICKUP_VOTE_RECORDED",
            payload={
                "pickup_proposal_id": updated.pickup_proposal_id,
                "voter_id": user.user_id,
                "vote": req.vote,
                "approval_status": updated.approval_status.value,
            },
        )
        return updated

    def confirm_pickup(
        self,
        user: UserProfile,
        group_id: str,
        proposal_id: str | None = None,
    ) -> tuple[RideGroup, TripRecord]:
        group = self.group_repo.require_group(group_id)
        if group.organiser_id != user.user_id and user.role != UserRole.ADMIN:
            raise AuthorizationError("Only the group organiser can finalise the pickup and group.")
        if group.group_status == GroupStatus.CONFIRMED:
            existing_trip = self.trip_repo.get_by_group_id(group_id)
            if existing_trip is not None:
                return group, existing_trip
            raise ConflictError("Group is already confirmed.")
        if group.group_status in (GroupStatus.CANCELLED, GroupStatus.COMPLETED, GroupStatus.EXPIRED):
            raise ConflictError(f"Cannot confirm pickup for {group.group_status.value} group.")

        proposals = self.pickup_repo.list_group_proposals(group_id)
        target: PickupProposal | None = None
        if proposal_id:
            target = next((p for p in proposals if p.pickup_proposal_id == proposal_id), None)
            if target is None:
                raise NotFoundError("Specified pickup proposal not found.")
        else:
            approved_list = [p for p in proposals if p.approval_status == PickupApprovalStatus.APPROVED]
            if approved_list:
                target = approved_list[-1]

        if target is None or target.approval_status != PickupApprovalStatus.APPROVED:
            raise ConflictError(
                "An approved pickup proposal meeting the group confirmation policy is required before finalising."
            )

        now = utc_now_iso()
        confirmed_summary = PickupPointSummary(
            point_id=target.pickup_point_id,
            name=target.location_name,
            approximate_address=target.approximate_address,
            coordinates=target.coordinates,
        )

        # Mark proposal as CONFIRMED
        confirmed_proposal = target.model_copy(
            update={
                "final_confirmation_status": FinalConfirmationStatus.CONFIRMED,
                "version": target.version + 1,
                "updated_at": now,
            }
        )
        self.pickup_repo.save_proposal_optimistic(confirmed_proposal, target.version)

        # Update group to CONFIRMED
        confirmed_group = group.model_copy(
            update={
                "confirmed_pickup_point": confirmed_summary,
                "group_status": GroupStatus.CONFIRMED,
                "updated_at": now,
            }
        )
        self.group_repo.save_group(confirmed_group)

        # Update linked member travel posts to CONFIRMED
        members = self.group_repo.list_members(group_id)
        for m in members:
            if m.post_id:
                post = self.post_repo.get_by_id(m.post_id)
                if post and post.post_status == PostStatus.GROUPED:
                    self.post_repo.save(
                        post.model_copy(
                            update={"post_status": PostStatus.CONFIRMED, "updated_at": now}
                        )
                    )

        # Create digital trip record
        scheduled_departure = f"{group.departure_date}T{group.departure_window.start}:00"
        trip = TripRecord(
            trip_id=generate_id("trip"),
            group_id=group.group_id,
            university_id=group.university_id,
            participant_ids=list(group.member_ids),
            destination=TripDestination(
                destination_id=group.destination_id,
                destination_name=group.destination_name,
                destination_type=group.destination_type,
            ),
            confirmed_pickup_point=confirmed_summary,
            scheduled_departure=scheduled_departure,
            trip_status=TripStatus.CONFIRMED,
            created_at=now,
            updated_at=now,
        )
        self.trip_repo.create_trip_tx(trip)

        # Schedule 24h & 2h EventBridge departure reminders
        self.notification_service.schedule_departure_reminders(
            group_id=group.group_id,
            university_id=group.university_id,
            departure_date=group.departure_date,
            window_start=group.departure_window.start,
            destination_name=group.destination_name,
            participant_ids=list(group.member_ids),
        )

        # Notify all group members
        self.notification_service.emit_email_notification(
            university_id=group.university_id,
            recipient_user_ids=list(group.member_ids),
            group_id=group.group_id,
            event_type="PICKUP_AND_GROUP_CONFIRMED",
            subject=f"SaathRide: Shared ride confirmed for {group.destination_name}",
            body=(
                f"Your shared ride group {group.group_id} on {group.departure_date} "
                f"({group.departure_window.start}-{group.departure_window.end}) is CONFIRMED. "
                f"Pickup point: {confirmed_summary.name} ({confirmed_summary.approximate_address}). "
                f"Trip ID: {trip.trip_id}."
            ),
        )
        self.notification_service.publish_group_update(
            group_id=group.group_id,
            university_id=group.university_id,
            event_type="PICKUP_CONFIRMED",
            payload={
                "group_status": GroupStatus.CONFIRMED.value,
                "trip_id": trip.trip_id,
                "confirmed_pickup_point": confirmed_summary.model_dump(),
            },
        )
        return confirmed_group, trip

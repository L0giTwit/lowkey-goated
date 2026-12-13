"""FastAPI dependency container for repositories, AWS clients, services, and RBAC."""

from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Header, Request

from app.config import Settings, get_settings
from app.integrations.appsync import AppSyncClient
from app.integrations.cognito import CognitoAdminClient, TokenVerifier
from app.integrations.dynamodb import get_table
from app.integrations.eventbridge import EventBridgeSchedulerClient
from app.integrations.location import LocationClient
from app.integrations.ses import SESClient
from app.integrations.sqs import SQSClient
from app.integrations.stepfunctions import StepFunctionsClient
from app.models.domain import UserProfile
from app.models.enums import UserRole
from app.repositories.group_repo import GroupRepository
from app.repositories.notification_repo import NotificationAndIdempotencyRepository
from app.repositories.pickup_repo import PickupRepository
from app.repositories.report_repo import ReportRepository
from app.repositories.travel_post_repo import TravelPostRepository
from app.repositories.trip_repo import TripRepository
from app.repositories.user_repo import UserRepository
from app.services.board_service import BoardService
from app.services.group_service import GroupService
from app.services.matching_service import MatchingService
from app.services.notification_service import NotificationService
from app.services.pickup_service import PickupService
from app.services.report_service import ReportService
from app.services.routing_service import RoutingService
from app.services.travel_post_service import TravelPostService
from app.services.trip_service import TripService
from app.services.user_service import UserService
from app.utils.exceptions import AuthenticationError, AuthorizationError, ConflictError
from app.utils.security import hash_payload


@dataclass
class ServiceContainer:
    settings: Settings
    table: Any
    user_repo: UserRepository
    post_repo: TravelPostRepository
    group_repo: GroupRepository
    pickup_repo: PickupRepository
    trip_repo: TripRepository
    report_repo: ReportRepository
    notif_repo: NotificationAndIdempotencyRepository
    token_verifier: TokenVerifier
    location_client: LocationClient
    sqs_client: SQSClient
    ses_client: SESClient
    scheduler_client: EventBridgeSchedulerClient
    appsync_client: AppSyncClient
    sfn_client: StepFunctionsClient
    notification_service: NotificationService
    routing_service: RoutingService
    matching_service: MatchingService
    user_service: UserService
    post_service: TravelPostService
    board_service: BoardService
    group_service: GroupService
    pickup_service: PickupService
    trip_service: TripService
    report_service: ReportService


def build_container(settings: Settings | None = None, table: Any = None) -> ServiceContainer:
    cfg = settings or get_settings()
    ddb_table = table if table is not None else get_table(cfg)

    user_repo = UserRepository(ddb_table)
    post_repo = TravelPostRepository(ddb_table)
    group_repo = GroupRepository(ddb_table)
    pickup_repo = PickupRepository(ddb_table)
    trip_repo = TripRepository(ddb_table)
    report_repo = ReportRepository(ddb_table)
    notif_repo = NotificationAndIdempotencyRepository(ddb_table)

    token_verifier = TokenVerifier(cfg)
    cognito_admin = CognitoAdminClient(cfg)
    location_client = LocationClient(cfg)
    sqs_client = SQSClient(cfg)
    ses_client = SESClient(cfg)
    scheduler_client = EventBridgeSchedulerClient(cfg)
    appsync_client = AppSyncClient(cfg)
    sfn_client = StepFunctionsClient(cfg)

    notification_service = NotificationService(
        notif_repo=notif_repo,
        user_repo=user_repo,
        sqs_client=sqs_client,
        ses_client=ses_client,
        scheduler_client=scheduler_client,
        appsync_client=appsync_client,
    )
    routing_service = RoutingService(location_client=location_client, settings=cfg)
    matching_service = MatchingService(
        post_repo=post_repo,
        pickup_repo=pickup_repo,
        routing_service=routing_service,
        settings=cfg,
    )
    user_service = UserService(
        user_repo=user_repo,
        report_repo=report_repo,
        cognito_admin=cognito_admin,
        settings=cfg,
    )
    post_service = TravelPostService(
        post_repo=post_repo,
        notification_service=notification_service,
    )
    board_service = BoardService(
        post_repo=post_repo,
        matching_service=matching_service,
    )
    group_service = GroupService(
        group_repo=group_repo,
        post_repo=post_repo,
        pickup_repo=pickup_repo,
        user_repo=user_repo,
        notification_service=notification_service,
    )
    pickup_service = PickupService(
        pickup_repo=pickup_repo,
        group_repo=group_repo,
        post_repo=post_repo,
        trip_repo=trip_repo,
        notification_service=notification_service,
        settings=cfg,
    )
    trip_service = TripService(
        trip_repo=trip_repo,
        group_repo=group_repo,
        post_repo=post_repo,
        notification_service=notification_service,
    )
    report_service = ReportService(
        report_repo=report_repo,
        notification_service=notification_service,
        sqs_client=sqs_client,
        sfn_client=sfn_client,
    )

    return ServiceContainer(
        settings=cfg,
        table=ddb_table,
        user_repo=user_repo,
        post_repo=post_repo,
        group_repo=group_repo,
        pickup_repo=pickup_repo,
        trip_repo=trip_repo,
        report_repo=report_repo,
        notif_repo=notif_repo,
        token_verifier=token_verifier,
        location_client=location_client,
        sqs_client=sqs_client,
        ses_client=ses_client,
        scheduler_client=scheduler_client,
        appsync_client=appsync_client,
        sfn_client=sfn_client,
        notification_service=notification_service,
        routing_service=routing_service,
        matching_service=matching_service,
        user_service=user_service,
        post_service=post_service,
        board_service=board_service,
        group_service=group_service,
        pickup_service=pickup_service,
        trip_service=trip_service,
        report_service=report_service,
    )


def get_container(request: Request) -> ServiceContainer:
    container: ServiceContainer | None = getattr(request.app.state, "container", None)
    if container is None:
        container = build_container()
        request.app.state.container = container
    return container


def get_authenticated_user(
    authorization: str | None = Header(default=None),
    container: ServiceContainer = Depends(get_container),
) -> UserProfile:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthenticationError("Missing or malformed Authorization bearer token.")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise AuthenticationError("Empty bearer token.")
    claims = container.token_verifier.verify_token(token)
    return container.user_service.get_or_provision_from_claims(claims)


def get_verified_user(
    user: UserProfile = Depends(get_authenticated_user),
    container: ServiceContainer = Depends(get_container),
) -> UserProfile:
    return container.user_service.assert_active_verified(user)


def get_admin_user(
    user: UserProfile = Depends(get_verified_user),
) -> UserProfile:
    if user.role != UserRole.ADMIN:
        raise AuthorizationError("Administrator access required.")
    return user


async def enforce_idempotency(
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> None:
    """Optional Idempotency-Key header enforcement for mutating endpoints."""
    if not idempotency_key:
        return
    body = await request.body()
    acquired = container.notif_repo.try_acquire_idempotency_key(
        scope=f"{user.user_id}:{request.method}:{request.url.path}",
        key=idempotency_key,
        payload_hash=hash_payload(body.decode("utf-8", errors="ignore")),
    )
    if not acquired:
        raise ConflictError(
            "Duplicate request detected for the supplied Idempotency-Key.",
            error_code="DUPLICATE_IDEMPOTENCY_KEY",
        )

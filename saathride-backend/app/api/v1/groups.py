"""Shared ride group and join request endpoints."""

from fastapi import APIRouter, Depends, status

from app.dependencies import ServiceContainer, enforce_idempotency, get_container, get_verified_user
from app.models.domain import UserProfile
from app.schemas.groups import (
    GroupCreateRequest,
    GroupJoinRequestCreate,
    GroupMemberInfo,
    GroupResponse,
    JoinRequestResponse,
)

router = APIRouter(tags=["Shared Ride Groups"])


@router.post(
    "/groups",
    response_model=GroupResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_idempotency)],
)
def create_group(
    req: GroupCreateRequest,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> GroupResponse:
    group = container.group_service.create_group(user, req)
    return GroupResponse.model_validate(group.model_dump())


@router.get("/groups/my", response_model=list[GroupResponse])
def list_my_groups(
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> list[GroupResponse]:
    groups = container.group_service.list_my_groups(user)
    return [GroupResponse.model_validate(g.model_dump()) for g in groups]


@router.get("/groups/{group_id}", response_model=GroupResponse)
def get_group(
    group_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> GroupResponse:
    group = container.group_service.get_group(user, group_id)
    return GroupResponse.model_validate(group.model_dump())


@router.get("/groups/{group_id}/members", response_model=list[GroupMemberInfo])
def get_group_members(
    group_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> list[GroupMemberInfo]:
    return container.group_service.get_group_members(user, group_id)


@router.post(
    "/groups/{group_id}/join",
    response_model=JoinRequestResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_idempotency)],
)
def request_join_group(
    group_id: str,
    req: GroupJoinRequestCreate,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> JoinRequestResponse:
    join_req = container.group_service.request_to_join(user, group_id, req)
    return JoinRequestResponse.model_validate(join_req.model_dump())


@router.post("/groups/{group_id}/leave", response_model=GroupResponse)
def leave_group(
    group_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> GroupResponse:
    group = container.group_service.leave_group(user, group_id)
    return GroupResponse.model_validate(group.model_dump())


@router.post("/groups/{group_id}/cancel", response_model=GroupResponse)
def cancel_group(
    group_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> GroupResponse:
    group = container.group_service.cancel_group(user, group_id)
    return GroupResponse.model_validate(group.model_dump())


@router.get("/join-requests/my", response_model=list[JoinRequestResponse])
def list_my_join_requests(
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> list[JoinRequestResponse]:
    reqs = container.group_service.list_my_join_requests(user)
    return [JoinRequestResponse.model_validate(r.model_dump()) for r in reqs]


@router.get("/groups/{group_id}/requests", response_model=list[JoinRequestResponse])
def list_group_join_requests(
    group_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> list[JoinRequestResponse]:
    reqs = container.group_service.list_group_join_requests(user, group_id)
    return [JoinRequestResponse.model_validate(r.model_dump()) for r in reqs]


@router.post("/join-requests/{request_id}/accept", response_model=GroupResponse)
def accept_join_request(
    request_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> GroupResponse:
    group = container.group_service.accept_join_request(user, request_id)
    return GroupResponse.model_validate(group.model_dump())


@router.post("/join-requests/{request_id}/reject", response_model=JoinRequestResponse)
def reject_join_request(
    request_id: str,
    user: UserProfile = Depends(get_verified_user),
    container: ServiceContainer = Depends(get_container),
) -> JoinRequestResponse:
    join_req = container.group_service.reject_join_request(user, request_id)
    return JoinRequestResponse.model_validate(join_req.model_dump())

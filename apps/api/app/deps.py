from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from flowmind_db import get_session_factory
from flowmind_db.models import User, Workspace, WorkspaceMember
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.security import TokenError, decode_token

_bearer = HTTPBearer(auto_error=False)


def token_is_stale(token_version: int, user: User) -> bool:
    """True if the token's "ver" claim doesn't match the user's current
    token_version — bumped on password reset, so every token issued before
    the reset is rejected regardless of its expiry."""
    return token_version != user.token_version


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    try:
        payload = decode_token(credentials.credentials, "access")
    except TokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")
    if token_is_stale(payload.get("ver", 0), user):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session no longer valid — please log in again")
    return user


async def get_current_workspace(
    x_workspace_id: str | None = Header(None, alias="X-Workspace-Id"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Workspace:
    """Resolves the active workspace from the X-Workspace-Id header, verifying
    the current user is a member. Falls back to the user's first workspace."""
    if x_workspace_id:
        try:
            workspace_uuid = uuid.UUID(x_workspace_id)
        except ValueError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid workspace id") from exc
        membership = await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace_uuid,
                WorkspaceMember.user_id == current_user.id,
            )
        )
        if membership.scalar_one_or_none() is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not a member of this workspace")
        workspace = await db.get(Workspace, workspace_uuid)
        if workspace is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Workspace not found")
        return workspace

    result = await db.execute(
        select(Workspace)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == current_user.id)
        .limit(1)
    )
    workspace = result.scalar_one_or_none()
    if workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User has no workspace")
    return workspace


class Pagination:
    def __init__(self, page: int = 1, page_size: int = 20):
        self.page = max(1, page)
        self.page_size = min(max(1, page_size), 100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

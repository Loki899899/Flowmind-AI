import logging
import re
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from flowmind_db.enums import EventType, UserRole
from flowmind_db.models import User, Workspace, WorkspaceMember
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_user, get_db, token_is_stale
from app.events import emit_event
from app.rate_limit import limiter
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MeResponse,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserOut,
)
from app.schemas.workspace import WorkspaceOut
from app.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    create_reset_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.token_blacklist import is_revoked, revoke_jti

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


def _remaining_ttl(exp: int) -> int:
    return exp - int(time.time())


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    return f"{base}-{uuid.uuid4().hex[:6]}"


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register(request: Request, payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    await db.flush()

    workspace = Workspace(name=payload.workspace_name, slug=_slugify(payload.workspace_name))
    db.add(workspace)
    await db.flush()

    db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=UserRole.OWNER))
    await emit_event(
        db,
        workspace_id=workspace.id,
        type=EventType.USER_LOGGEDIN,
        source="auth",
        actor_id=user.id,
        payload={"reason": "registration"},
    )
    await db.commit()

    return TokenResponse(
        access_token=create_access_token(str(user.id), str(workspace.id), user.token_version),
        refresh_token=create_refresh_token(str(user.id), user.token_version),
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
async def login(request: Request, payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")

    membership = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.user_id == user.id).limit(1)
    )
    member = membership.scalar_one_or_none()
    if member:
        await emit_event(
            db,
            workspace_id=member.workspace_id,
            type=EventType.USER_LOGGEDIN,
            source="auth",
            actor_id=user.id,
            payload={},
        )
        await db.commit()

    return TokenResponse(
        access_token=create_access_token(str(user.id), str(member.workspace_id) if member else None, user.token_version),
        refresh_token=create_refresh_token(str(user.id), user.token_version),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    try:
        claims = decode_token(payload.refresh_token, "refresh")
    except TokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token") from exc
    if await is_revoked(claims["jti"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token has been revoked")
    user = await db.get(User, uuid.UUID(claims["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")
    if token_is_stale(claims.get("ver", 0), user):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session no longer valid — please log in again")

    # rotate: this refresh token is now single-use, so it can't be replayed
    await revoke_jti(claims["jti"], _remaining_ttl(claims["exp"]))

    return TokenResponse(
        access_token=create_access_token(str(user.id), token_version=user.token_version),
        refresh_token=create_refresh_token(str(user.id), user.token_version),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: RefreshRequest) -> None:
    try:
        claims = decode_token(payload.refresh_token, "refresh")
    except TokenError:
        return  # already invalid/expired — nothing to revoke, logout is idempotent
    await revoke_jti(claims["jti"], _remaining_ttl(claims["exp"]))


@router.post("/forgot-password", response_model=MessageResponse, status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("5/minute")
async def forgot_password(request: Request, payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)) -> MessageResponse:
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()
    if user is not None:
        token = create_reset_token(str(user.id))
        # No real mail transport in this project (mocked integrations are
        # per-workspace business tools, not system auth email) — log it,
        # same role a console email backend plays in local dev.
        logger.info("Password reset requested for %s — reset token: %s", user.email, token)
    return MessageResponse(message="If that email is registered, a password reset link has been sent.")


@router.post("/reset-password", response_model=MessageResponse)
@limiter.limit("5/minute")
async def reset_password(request: Request, payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)) -> MessageResponse:
    try:
        claims = decode_token(payload.token, "reset")
    except TokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired reset token") from exc
    if await is_revoked(claims["jti"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired reset token")
    user = await db.get(User, uuid.UUID(claims["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired reset token")

    user.hashed_password = hash_password(payload.new_password)
    user.token_version += 1  # invalidates every access/refresh token issued before this reset
    await db.commit()
    await revoke_jti(claims["jti"], _remaining_ttl(claims["exp"]))  # reset token itself is one-time use
    return MessageResponse(message="Password has been reset. Please log in again.")


@router.get("/me", response_model=MeResponse)
async def me(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> MeResponse:
    result = await db.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    workspaces = [
        WorkspaceOut(
            id=ws.id, name=ws.name, slug=ws.slug, logo_url=ws.logo_url, plan=ws.plan, role=role.value
        )
        for ws, role in result.all()
    ]
    return MeResponse(user=UserOut.model_validate(current_user), workspaces=workspaces)

import uuid

from fastapi import APIRouter, Depends, HTTPException
from flowmind_db.enums import UserRole
from flowmind_db.models import User, Workspace, WorkspaceMember
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import record_audit
from app.deps import get_current_user, get_db
from app.routers.auth import _slugify
from app.schemas.workspace import AddMemberRequest, MemberOut, UpdateMemberRoleRequest, WorkspaceOut

router = APIRouter(prefix="/workspaces", tags=["workspaces"])

_MANAGER_ROLES = {UserRole.OWNER, UserRole.ADMIN}


@router.get("", response_model=list[WorkspaceOut])
async def list_workspaces(
    current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> list[WorkspaceOut]:
    result = await db.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == current_user.id)
    )
    return [
        WorkspaceOut(id=ws.id, name=ws.name, slug=ws.slug, logo_url=ws.logo_url, plan=ws.plan, role=role.value)
        for ws, role in result.all()
    ]


@router.post("", response_model=WorkspaceOut, status_code=201)
async def create_workspace(
    name: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> WorkspaceOut:
    workspace = Workspace(name=name, slug=_slugify(name))
    db.add(workspace)
    await db.flush()
    db.add(WorkspaceMember(workspace_id=workspace.id, user_id=current_user.id, role=UserRole.OWNER))
    await db.commit()
    return WorkspaceOut(
        id=workspace.id, name=workspace.name, slug=workspace.slug, logo_url=None, plan=workspace.plan,
        role=UserRole.OWNER.value,
    )


async def _get_membership(db: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID) -> WorkspaceMember:
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id
        )
    )
    membership = result.scalar_one_or_none()
    if membership is None:
        raise HTTPException(404, "Not a member of this workspace")
    return membership


def _require_manager(membership: WorkspaceMember) -> None:
    if membership.role not in _MANAGER_ROLES:
        raise HTTPException(403, "Only workspace owners and admins can manage members")


@router.get("/{workspace_id}/members", response_model=list[MemberOut])
async def list_members(
    workspace_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> list[MemberOut]:
    await _get_membership(db, workspace_id, current_user.id)
    result = await db.execute(
        select(WorkspaceMember, User)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.created_at)
    )
    return [
        MemberOut(
            id=member.id, user_id=user.id, email=user.email, full_name=user.full_name,
            role=member.role.value, created_at=member.created_at,
        )
        for member, user in result.all()
    ]


@router.post("/{workspace_id}/members", response_model=MemberOut, status_code=201)
async def add_member(
    workspace_id: uuid.UUID,
    payload: AddMemberRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemberOut:
    """Adds an existing registered user to the workspace by email. There's no
    email delivery in this build, so this isn't a real invite flow — the
    person must already have a FlowMind AI account."""
    caller_membership = await _get_membership(db, workspace_id, current_user.id)
    _require_manager(caller_membership)

    try:
        role = UserRole(payload.role)
    except ValueError as exc:
        raise HTTPException(400, f"Invalid role '{payload.role}'") from exc

    target_user = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if target_user is None:
        raise HTTPException(404, "No FlowMind AI account with that email — they need to register first")

    existing = (
        await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == target_user.id
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(409, "Already a member of this workspace")

    member = WorkspaceMember(workspace_id=workspace_id, user_id=target_user.id, role=role)
    db.add(member)
    await db.flush()
    await record_audit(
        db,
        workspace_id=workspace_id,
        actor_id=current_user.id,
        action="member.added",
        resource_type="workspace_member",
        resource_id=member.id,
        metadata={"email": target_user.email, "role": role.value},
    )
    await db.commit()
    return MemberOut(
        id=member.id, user_id=target_user.id, email=target_user.email, full_name=target_user.full_name,
        role=role.value, created_at=member.created_at,
    )


@router.patch("/{workspace_id}/members/{member_id}", response_model=MemberOut)
async def update_member_role(
    workspace_id: uuid.UUID,
    member_id: uuid.UUID,
    payload: UpdateMemberRoleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemberOut:
    caller_membership = await _get_membership(db, workspace_id, current_user.id)
    _require_manager(caller_membership)

    try:
        role = UserRole(payload.role)
    except ValueError as exc:
        raise HTTPException(400, f"Invalid role '{payload.role}'") from exc

    member = await db.get(WorkspaceMember, member_id)
    if member is None or member.workspace_id != workspace_id:
        raise HTTPException(404, "Member not found")

    member.role = role
    await db.flush()
    target_user = await db.get(User, member.user_id)
    await record_audit(
        db,
        workspace_id=workspace_id,
        actor_id=current_user.id,
        action="member.role_updated",
        resource_type="workspace_member",
        resource_id=member.id,
        metadata={"role": role.value},
    )
    await db.commit()
    return MemberOut(
        id=member.id, user_id=member.user_id, email=target_user.email, full_name=target_user.full_name,
        role=role.value, created_at=member.created_at,
    )


@router.delete("/{workspace_id}/members/{member_id}", status_code=204)
async def remove_member(
    workspace_id: uuid.UUID,
    member_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    caller_membership = await _get_membership(db, workspace_id, current_user.id)
    _require_manager(caller_membership)

    member = await db.get(WorkspaceMember, member_id)
    if member is None or member.workspace_id != workspace_id:
        raise HTTPException(404, "Member not found")

    if member.role == UserRole.OWNER:
        owner_count = (
            await db.execute(
                select(WorkspaceMember).where(
                    WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.role == UserRole.OWNER
                )
            )
        ).scalars().all()
        if len(owner_count) <= 1:
            raise HTTPException(400, "Cannot remove the last owner of a workspace")

    await record_audit(
        db,
        workspace_id=workspace_id,
        actor_id=current_user.id,
        action="member.removed",
        resource_type="workspace_member",
        resource_id=member.id,
        metadata={"user_id": str(member.user_id)},
    )
    await db.delete(member)
    await db.commit()

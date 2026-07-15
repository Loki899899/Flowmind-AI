import difflib
import uuid

from fastapi import APIRouter, Depends, HTTPException
from flowmind_db.models import Prompt, PromptVersion, User, Workspace
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import record_audit
from app.deps import get_current_user, get_current_workspace, get_db
from app.schemas.prompt import (
    PromptCreate,
    PromptDetailOut,
    PromptOut,
    PromptRollbackRequest,
    PromptVersionCreate,
    PromptVersionOut,
)

router = APIRouter(prefix="/prompts", tags=["prompts"])


async def _get_owned_prompt(db: AsyncSession, workspace: Workspace, prompt_id: uuid.UUID) -> Prompt:
    prompt = await db.get(Prompt, prompt_id)
    if prompt is None or prompt.workspace_id != workspace.id:
        raise HTTPException(404, "Prompt not found")
    return prompt


def _detail(prompt: Prompt) -> PromptDetailOut:
    return PromptDetailOut(
        **PromptOut.model_validate(prompt).model_dump(),
        versions=[PromptVersionOut.model_validate(v) for v in prompt.versions],
    )


@router.get("", response_model=list[PromptOut])
async def list_prompts(
    agent_role: str | None = None, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> list[PromptOut]:
    stmt = select(Prompt).where(Prompt.workspace_id == workspace.id)
    if agent_role:
        stmt = stmt.where(Prompt.agent_role == agent_role)
    items = (await db.execute(stmt.order_by(Prompt.updated_at.desc()))).scalars().all()
    return [PromptOut.model_validate(p) for p in items]


@router.post("", response_model=PromptDetailOut, status_code=201)
async def create_prompt(
    payload: PromptCreate,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PromptDetailOut:
    prompt = Prompt(
        workspace_id=workspace.id, name=payload.name, description=payload.description,
        agent_role=payload.agent_role, tags=payload.tags,
    )
    db.add(prompt)
    await db.flush()
    version = PromptVersion(prompt_id=prompt.id, version_number=1, content=payload.content)
    db.add(version)
    await db.flush()
    prompt.current_version_id = version.id
    await record_audit(
        db, workspace_id=workspace.id, actor_id=current_user.id, action="prompt.created",
        resource_type="prompt", resource_id=prompt.id, metadata={"name": prompt.name},
    )
    await db.commit()
    await db.refresh(prompt)
    return _detail(prompt)


@router.get("/{prompt_id}", response_model=PromptDetailOut)
async def get_prompt(
    prompt_id: uuid.UUID, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> PromptDetailOut:
    prompt = await _get_owned_prompt(db, workspace, prompt_id)
    return _detail(prompt)


@router.post("/{prompt_id}/versions", response_model=PromptDetailOut, status_code=201)
async def add_version(
    prompt_id: uuid.UUID,
    payload: PromptVersionCreate,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PromptDetailOut:
    prompt = await _get_owned_prompt(db, workspace, prompt_id)
    next_number = max((v.version_number for v in prompt.versions), default=0) + 1
    version = PromptVersion(
        prompt_id=prompt.id, version_number=next_number, content=payload.content, change_note=payload.change_note
    )
    db.add(version)
    await db.flush()
    prompt.current_version_id = version.id
    await record_audit(
        db, workspace_id=workspace.id, actor_id=current_user.id, action="prompt.version_added",
        resource_type="prompt", resource_id=prompt.id, metadata={"version_number": next_number},
    )
    await db.commit()
    await db.refresh(prompt)
    return _detail(prompt)


@router.post("/{prompt_id}/rollback", response_model=PromptDetailOut)
async def rollback_prompt(
    prompt_id: uuid.UUID,
    payload: PromptRollbackRequest,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PromptDetailOut:
    prompt = await _get_owned_prompt(db, workspace, prompt_id)
    target = next((v for v in prompt.versions if v.id == payload.version_id), None)
    if target is None:
        raise HTTPException(404, "Version not found on this prompt")
    prompt.current_version_id = target.id
    await record_audit(
        db, workspace_id=workspace.id, actor_id=current_user.id, action="prompt.rolled_back",
        resource_type="prompt", resource_id=prompt.id, metadata={"version_number": target.version_number},
    )
    await db.commit()
    await db.refresh(prompt)
    return _detail(prompt)


@router.get("/{prompt_id}/diff")
async def diff_versions(
    prompt_id: uuid.UUID,
    from_version: int,
    to_version: int,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> dict:
    prompt = await _get_owned_prompt(db, workspace, prompt_id)
    by_number = {v.version_number: v for v in prompt.versions}
    if from_version not in by_number or to_version not in by_number:
        raise HTTPException(404, "Version not found")
    a = by_number[from_version].content.splitlines(keepends=True)
    b = by_number[to_version].content.splitlines(keepends=True)
    diff = list(difflib.unified_diff(a, b, fromfile=f"v{from_version}", tofile=f"v{to_version}"))
    return {"from_version": from_version, "to_version": to_version, "diff": "".join(diff)}

from fastapi import APIRouter, Depends
from flowmind_db.models import User, Workspace
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import record_audit
from app.config import get_settings
from app.deps import get_current_user, get_current_workspace, get_db
from app.schemas.settings import WorkspaceSettingsOut, WorkspaceSettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])


def _merged(workspace: Workspace) -> WorkspaceSettingsOut:
    app_settings = get_settings()
    stored = workspace.settings or {}
    return WorkspaceSettingsOut(
        llm_provider=stored.get("llm_provider") or app_settings.llm_provider,
        chat_model=stored.get("chat_model") or app_settings.openai_chat_model,
        embedding_model=stored.get("embedding_model") or app_settings.embedding_model,
        mock_llm=stored.get("mock_llm") if stored.get("mock_llm") is not None else app_settings.mock_llm,
        max_retries=stored.get("max_retries", 2),
        memory_window=stored.get("memory_window", 20),
    )


@router.get("", response_model=WorkspaceSettingsOut)
async def get_workspace_settings(workspace: Workspace = Depends(get_current_workspace)) -> WorkspaceSettingsOut:
    return _merged(workspace)


@router.patch("", response_model=WorkspaceSettingsOut)
async def update_workspace_settings(
    payload: WorkspaceSettingsUpdate,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceSettingsOut:
    updates = payload.model_dump(exclude_unset=True)
    workspace.settings = {**(workspace.settings or {}), **updates}
    await record_audit(
        db, workspace_id=workspace.id, actor_id=current_user.id, action="settings.updated",
        resource_type="workspace", resource_id=workspace.id, metadata=updates,
    )
    await db.commit()
    await db.refresh(workspace)
    return _merged(workspace)

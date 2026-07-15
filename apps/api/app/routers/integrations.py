import secrets
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from flowmind_db.enums import EventType, IntegrationStatus
from flowmind_db.models import Integration, User, Workspace
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import record_audit
from app.deps import get_current_user, get_current_workspace, get_db
from app.events import emit_event
from app.schemas.integration import (
    IntegrationCreate,
    IntegrationOut,
    IntegrationUpdate,
    TestConnectionResult,
)
from app.services.integrations import CATALOG, verify_connection

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/catalog")
async def get_catalog() -> dict:
    return CATALOG


@router.get("", response_model=list[IntegrationOut])
async def list_integrations(
    workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> list[IntegrationOut]:
    result = await db.execute(select(Integration).where(Integration.workspace_id == workspace.id))
    return [IntegrationOut.model_validate(i) for i in result.scalars().all()]


@router.post("", response_model=IntegrationOut, status_code=201)
async def create_integration(
    payload: IntegrationCreate,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> IntegrationOut:
    catalog_entry = CATALOG.get(payload.provider)
    if catalog_entry is None:
        raise HTTPException(400, f"Unknown provider '{payload.provider}'")
    integration = Integration(
        workspace_id=workspace.id,
        provider=payload.provider,
        name=payload.name or catalog_entry["name"],
        status=IntegrationStatus.DISCONNECTED,
        config=payload.config,
        supported_tools=catalog_entry["supported_tools"],
        webhook_url=f"/api/webhooks/{workspace.id}/{uuid.uuid4().hex[:12]}",
        webhook_secret=secrets.token_hex(16),
    )
    db.add(integration)
    await db.commit()
    return IntegrationOut.model_validate(integration)


async def _get_owned_integration(db: AsyncSession, workspace: Workspace, integration_id: uuid.UUID) -> Integration:
    integration = await db.get(Integration, integration_id)
    if integration is None or integration.workspace_id != workspace.id:
        raise HTTPException(404, "Integration not found")
    return integration


@router.patch("/{integration_id}", response_model=IntegrationOut)
async def update_integration(
    integration_id: uuid.UUID,
    payload: IntegrationUpdate,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> IntegrationOut:
    integration = await _get_owned_integration(db, workspace, integration_id)
    if payload.name is not None:
        integration.name = payload.name
    if payload.config is not None:
        integration.config = payload.config
    await db.commit()
    return IntegrationOut.model_validate(integration)


@router.delete("/{integration_id}", status_code=204)
async def delete_integration(
    integration_id: uuid.UUID,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    integration = await _get_owned_integration(db, workspace, integration_id)
    await record_audit(
        db,
        workspace_id=workspace.id,
        actor_id=current_user.id,
        action="integration.deleted",
        resource_type="integration",
        resource_id=integration.id,
        metadata={"provider": integration.provider.value},
    )
    await db.delete(integration)
    await db.commit()


@router.post("/{integration_id}/test", response_model=TestConnectionResult)
async def test_connection(
    integration_id: uuid.UUID,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> TestConnectionResult:
    integration = await _get_owned_integration(db, workspace, integration_id)
    result = await verify_connection(integration.provider.value, integration.config)
    integration.last_error = None if result["success"] else result["message"]
    await db.commit()
    return TestConnectionResult(**result)


@router.post("/{integration_id}/connect", response_model=IntegrationOut)
async def connect_integration(
    integration_id: uuid.UUID,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> IntegrationOut:
    integration = await _get_owned_integration(db, workspace, integration_id)
    result = await verify_connection(integration.provider.value, integration.config)
    integration.status = IntegrationStatus.CONNECTED if result["success"] else IntegrationStatus.ERROR
    integration.last_error = None if result["success"] else result["message"]
    integration.last_connected_at = datetime.now(timezone.utc).isoformat() if result["success"] else integration.last_connected_at
    if result["success"]:
        await emit_event(
            db,
            workspace_id=workspace.id,
            type=EventType.INTEGRATION_CONNECTED,
            source="integrations",
            entity_type="integration",
            entity_id=integration.id,
            payload={"provider": integration.provider.value},
        )
    await db.commit()
    return IntegrationOut.model_validate(integration)


@router.post("/{integration_id}/disconnect", response_model=IntegrationOut)
async def disconnect_integration(
    integration_id: uuid.UUID,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> IntegrationOut:
    integration = await _get_owned_integration(db, workspace, integration_id)
    integration.status = IntegrationStatus.DISCONNECTED
    await emit_event(
        db,
        workspace_id=workspace.id,
        type=EventType.INTEGRATION_DISCONNECTED,
        source="integrations",
        entity_type="integration",
        entity_id=integration.id,
        payload={"provider": integration.provider.value},
    )
    await record_audit(
        db,
        workspace_id=workspace.id,
        actor_id=current_user.id,
        action="integration.disconnected",
        resource_type="integration",
        resource_id=integration.id,
        metadata={"provider": integration.provider.value},
    )
    await db.commit()
    return IntegrationOut.model_validate(integration)

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from flowmind_db.enums import EventType, ExecutionStatus, WorkflowStatus
from flowmind_db.models import User, Workflow, WorkflowEdge, WorkflowExecution, WorkflowNode, Workspace
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import record_audit
from app.deps import Pagination, get_current_user, get_current_workspace, get_db
from app.events import emit_event
from app.schemas.common import Page
from app.schemas.workflow import (
    EdgeOut,
    NodeOut,
    WorkflowCreate,
    WorkflowDetailOut,
    WorkflowGraphUpdate,
    WorkflowOut,
    WorkflowRunRequest,
    WorkflowUpdate,
)
from app.worker import execute_workflow_task

router = APIRouter(prefix="/workflows", tags=["workflows"])


async def _get_owned_workflow(db: AsyncSession, workspace: Workspace, workflow_id: uuid.UUID) -> Workflow:
    workflow = await db.get(Workflow, workflow_id)
    if workflow is None or workflow.workspace_id != workspace.id:
        raise HTTPException(404, "Workflow not found")
    return workflow


@router.get("", response_model=Page[WorkflowOut])
async def list_workflows(
    search: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    page: int = 1,
    page_size: int = 20,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> Page[WorkflowOut]:
    pagination = Pagination(page, page_size)
    stmt = select(Workflow).where(Workflow.workspace_id == workspace.id)
    if search:
        stmt = stmt.where(or_(Workflow.name.ilike(f"%{search}%"), Workflow.description.ilike(f"%{search}%")))
    if status_filter:
        stmt = stmt.where(Workflow.status == status_filter)

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    stmt = stmt.order_by(Workflow.updated_at.desc()).offset(pagination.offset).limit(pagination.page_size)
    items = (await db.execute(stmt)).scalars().all()
    return Page(
        items=[WorkflowOut.model_validate(w) for w in items], total=total, page=pagination.page, page_size=pagination.page_size
    )


@router.post("", response_model=WorkflowDetailOut, status_code=201)
async def create_workflow(
    payload: WorkflowCreate,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowDetailOut:
    workflow = Workflow(
        workspace_id=workspace.id,
        created_by_id=current_user.id,
        name=payload.name,
        description=payload.description,
        trigger_type=payload.trigger_type,
        tags=payload.tags,
    )
    db.add(workflow)
    await db.flush()
    await emit_event(
        db,
        workspace_id=workspace.id,
        type=EventType.WORKFLOW_CREATED,
        source="workflows",
        actor_id=current_user.id,
        entity_type="workflow",
        entity_id=workflow.id,
        payload={"name": workflow.name},
    )
    await db.commit()
    await db.refresh(workflow)
    return WorkflowDetailOut(**WorkflowOut.model_validate(workflow).model_dump(), nodes=[], edges=[])


@router.get("/{workflow_id}", response_model=WorkflowDetailOut)
async def get_workflow(
    workflow_id: uuid.UUID, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> WorkflowDetailOut:
    workflow = await _get_owned_workflow(db, workspace, workflow_id)
    return WorkflowDetailOut(
        **WorkflowOut.model_validate(workflow).model_dump(),
        nodes=[NodeOut.model_validate(n) for n in workflow.nodes],
        edges=[EdgeOut.model_validate(e) for e in workflow.edges],
    )


@router.patch("/{workflow_id}", response_model=WorkflowOut)
async def update_workflow(
    workflow_id: uuid.UUID,
    payload: WorkflowUpdate,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> WorkflowOut:
    workflow = await _get_owned_workflow(db, workspace, workflow_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(workflow, field, value)
    await db.commit()
    await db.refresh(workflow)
    return WorkflowOut.model_validate(workflow)


@router.delete("/{workflow_id}", status_code=204)
async def delete_workflow(
    workflow_id: uuid.UUID,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    workflow = await _get_owned_workflow(db, workspace, workflow_id)
    await record_audit(
        db,
        workspace_id=workspace.id,
        actor_id=current_user.id,
        action="workflow.deleted",
        resource_type="workflow",
        resource_id=workflow.id,
        metadata={"name": workflow.name},
    )
    await db.delete(workflow)
    await db.commit()


@router.put("/{workflow_id}/graph", response_model=WorkflowDetailOut)
async def replace_graph(
    workflow_id: uuid.UUID,
    payload: WorkflowGraphUpdate,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowDetailOut:
    workflow = await _get_owned_workflow(db, workspace, workflow_id)
    for node in list(workflow.nodes):
        await db.delete(node)
    for edge in list(workflow.edges):
        await db.delete(edge)
    await db.flush()

    for node_in in payload.nodes:
        db.add(WorkflowNode(workflow_id=workflow.id, **node_in.model_dump()))
    for edge_in in payload.edges:
        db.add(WorkflowEdge(workflow_id=workflow.id, **edge_in.model_dump()))
    workflow.viewport = payload.viewport
    workflow.version += 1
    await record_audit(
        db, workspace_id=workspace.id, actor_id=current_user.id, action="workflow.graph_updated",
        resource_type="workflow", resource_id=workflow.id,
        metadata={"node_count": len(payload.nodes), "edge_count": len(payload.edges), "version": workflow.version},
    )
    await db.commit()
    await db.refresh(workflow)
    return WorkflowDetailOut(
        **WorkflowOut.model_validate(workflow).model_dump(),
        nodes=[NodeOut.model_validate(n) for n in workflow.nodes],
        edges=[EdgeOut.model_validate(e) for e in workflow.edges],
    )


@router.get("/{workflow_id}/export")
async def export_workflow(
    workflow_id: uuid.UUID, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> dict:
    workflow = await _get_owned_workflow(db, workspace, workflow_id)
    return {
        "name": workflow.name,
        "description": workflow.description,
        "trigger_type": workflow.trigger_type,
        "tags": workflow.tags,
        "viewport": workflow.viewport,
        "nodes": [NodeOut.model_validate(n).model_dump(exclude={"id"}) for n in workflow.nodes],
        "edges": [EdgeOut.model_validate(e).model_dump(exclude={"id"}) for e in workflow.edges],
    }


@router.post("/import", response_model=WorkflowDetailOut, status_code=201)
async def import_workflow(
    payload: dict,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowDetailOut:
    workflow = Workflow(
        workspace_id=workspace.id,
        created_by_id=current_user.id,
        name=payload.get("name", "Imported workflow"),
        description=payload.get("description"),
        trigger_type=payload.get("trigger_type", "manual"),
        tags=payload.get("tags", []),
        viewport=payload.get("viewport", {}),
    )
    db.add(workflow)
    await db.flush()
    for node_in in payload.get("nodes", []):
        db.add(WorkflowNode(workflow_id=workflow.id, **{k: v for k, v in node_in.items() if k != "id"}))
    for edge_in in payload.get("edges", []):
        db.add(WorkflowEdge(workflow_id=workflow.id, **{k: v for k, v in edge_in.items() if k != "id"}))
    await db.commit()
    await db.refresh(workflow)
    return WorkflowDetailOut(
        **WorkflowOut.model_validate(workflow).model_dump(),
        nodes=[NodeOut.model_validate(n) for n in workflow.nodes],
        edges=[EdgeOut.model_validate(e) for e in workflow.edges],
    )


@router.post("/{workflow_id}/run", response_model=dict, status_code=202)
async def run_workflow_endpoint(
    workflow_id: uuid.UUID,
    payload: WorkflowRunRequest,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> dict:
    workflow = await _get_owned_workflow(db, workspace, workflow_id)
    if workflow.status == WorkflowStatus.ARCHIVED:
        raise HTTPException(400, "Cannot run an archived workflow")
    execution = WorkflowExecution(
        workflow_id=workflow.id,
        workspace_id=workspace.id,
        triggered_by="manual",
        status=ExecutionStatus.QUEUED,
        input_payload={"input_text": payload.input_text, **payload.input_payload},
    )
    db.add(execution)
    await db.commit()
    await db.refresh(execution)
    execute_workflow_task.delay(str(execution.id))
    return {"execution_id": str(execution.id), "status": execution.status.value}

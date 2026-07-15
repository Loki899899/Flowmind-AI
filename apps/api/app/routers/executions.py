import asyncio
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from flowmind_db.enums import ExecutionStatus, StepStatus
from flowmind_db.models import Workspace, WorkflowExecution
from flowmind_db import get_session_factory
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.deps import Pagination, get_current_workspace, get_db
from app.schemas.common import Page
from app.schemas.execution import ExecutionDetailOut, ExecutionOut, ExecutionStepOut
from app.services.workflow_engine import approve_step
from app.worker import execute_workflow_task

router = APIRouter(prefix="/executions", tags=["executions"])

_TERMINAL = {ExecutionStatus.SUCCEEDED, ExecutionStatus.FAILED, ExecutionStatus.CANCELLED}


async def _get_owned_execution(db: AsyncSession, workspace: Workspace, execution_id: uuid.UUID) -> WorkflowExecution:
    execution = await db.get(WorkflowExecution, execution_id)
    if execution is None or execution.workspace_id != workspace.id:
        raise HTTPException(404, "Execution not found")
    return execution


@router.get("", response_model=Page[ExecutionOut])
async def list_executions(
    workflow_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> Page[ExecutionOut]:
    pagination = Pagination(page, page_size)
    stmt = select(WorkflowExecution).where(WorkflowExecution.workspace_id == workspace.id)
    if workflow_id:
        stmt = stmt.where(WorkflowExecution.workflow_id == workflow_id)
    if status_filter:
        stmt = stmt.where(WorkflowExecution.status == status_filter)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    stmt = stmt.order_by(WorkflowExecution.created_at.desc()).offset(pagination.offset).limit(pagination.page_size)
    items = (await db.execute(stmt)).scalars().all()
    return Page(items=[ExecutionOut.model_validate(e) for e in items], total=total, page=pagination.page, page_size=pagination.page_size)


@router.get("/{execution_id}", response_model=ExecutionDetailOut)
async def get_execution(
    execution_id: uuid.UUID, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> ExecutionDetailOut:
    execution = await _get_owned_execution(db, workspace, execution_id)
    return ExecutionDetailOut(
        **ExecutionOut.model_validate(execution).model_dump(),
        steps=[ExecutionStepOut.model_validate(s) for s in execution.steps],
    )


@router.get("/{execution_id}/stream")
async def stream_execution(
    execution_id: uuid.UUID, request: Request, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> EventSourceResponse:
    await _get_owned_execution(db, workspace, execution_id)  # 404s / ownership check up front

    async def event_generator():
        factory = get_session_factory()
        seen = 0
        while True:
            if await request.is_disconnected():
                break
            async with factory() as session:
                execution = await session.get(WorkflowExecution, execution_id)
                if execution is None:
                    break
                new_steps = execution.steps[seen:]
                for step in new_steps:
                    yield {"event": "step", "data": ExecutionStepOut.model_validate(step).model_dump_json()}
                seen = len(execution.steps)
                yield {"event": "status", "data": json.dumps({"status": execution.status.value})}
                if execution.status in _TERMINAL:
                    break
            await asyncio.sleep(0.6)

    return EventSourceResponse(event_generator())


@router.post("/{execution_id}/approve", response_model=ExecutionDetailOut)
async def approve_execution_step(
    execution_id: uuid.UUID,
    node_key: str,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> ExecutionDetailOut:
    execution = await _get_owned_execution(db, workspace, execution_id)
    if execution.status != ExecutionStatus.WAITING_APPROVAL:
        raise HTTPException(400, "Execution is not waiting for approval")
    await approve_step(db, execution, node_key)
    execute_workflow_task.delay(str(execution.id))
    await db.refresh(execution)
    return ExecutionDetailOut(
        **ExecutionOut.model_validate(execution).model_dump(),
        steps=[ExecutionStepOut.model_validate(s) for s in execution.steps],
    )


@router.post("/{execution_id}/retry", response_model=dict, status_code=202)
async def retry_execution(
    execution_id: uuid.UUID, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> dict:
    """Re-queues a failed run. Steps already SUCCEEDED are replayed from
    their stored output rather than re-executed (see workflow_engine's
    resume logic), so retries only redo the node that failed onward."""
    execution = await _get_owned_execution(db, workspace, execution_id)
    if execution.status != ExecutionStatus.FAILED:
        raise HTTPException(400, "Only failed executions can be retried")
    execution.status = ExecutionStatus.QUEUED
    execution.error = None
    for step in execution.steps:
        if step.status == StepStatus.FAILED:
            await db.delete(step)
    await db.commit()
    execute_workflow_task.delay(str(execution.id))
    return {"execution_id": str(execution.id), "status": "queued"}


@router.post("/{execution_id}/cancel", response_model=ExecutionOut)
async def cancel_execution(
    execution_id: uuid.UUID, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> ExecutionOut:
    execution = await _get_owned_execution(db, workspace, execution_id)
    if execution.status in _TERMINAL:
        raise HTTPException(400, "Execution already finished")
    execution.status = ExecutionStatus.CANCELLED
    await db.commit()
    return ExecutionOut.model_validate(execution)

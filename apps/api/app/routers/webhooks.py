import uuid

from fastapi import APIRouter, HTTPException, Request
from flowmind_db import get_session_factory
from flowmind_db.enums import ExecutionStatus, WorkflowStatus
from flowmind_db.models import Integration, Workflow, WorkflowExecution
from sqlalchemy import select

from app.worker import execute_workflow_task

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/{workspace_id}/{token}", status_code=202)
async def receive_webhook(workspace_id: uuid.UUID, token: str, request: Request) -> dict:
    """Inbound trigger for any external system (CRM, ticketing, form
    submission, etc). Fires every ACTIVE workflow in the workspace whose
    trigger_type is 'webhook' — this is what turns 'customer submits
    complaint' into a running agent pipeline in the product's example flow."""
    body = await request.json() if await request.body() else {}
    expected_path = f"/api/webhooks/{workspace_id}/{token}"

    factory = get_session_factory()
    async with factory() as db:
        integration = (
            await db.execute(select(Integration).where(Integration.webhook_url == expected_path))
        ).scalar_one_or_none()
        if integration is None:
            raise HTTPException(404, "Unknown webhook endpoint")

        workflows = (
            await db.execute(
                select(Workflow).where(
                    Workflow.workspace_id == workspace_id,
                    Workflow.trigger_type == "webhook",
                    Workflow.status == WorkflowStatus.ACTIVE,
                )
            )
        ).scalars().all()

        execution_ids = []
        for workflow in workflows:
            execution = WorkflowExecution(
                workflow_id=workflow.id,
                workspace_id=workspace_id,
                triggered_by=f"webhook:{integration.provider.value}",
                status=ExecutionStatus.QUEUED,
                input_payload={"input_text": body.get("text", ""), **body},
            )
            db.add(execution)
            await db.flush()
            execution_ids.append(execution.id)
        await db.commit()

    for execution_id in execution_ids:
        execute_workflow_task.delay(str(execution_id))

    return {"triggered_workflows": len(execution_ids), "execution_ids": [str(i) for i in execution_ids]}

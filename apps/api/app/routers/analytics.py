from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from flowmind_db.enums import ExecutionStatus, IntegrationStatus
from flowmind_db.models import Evaluation, Event, ExecutionStep, Integration, Workflow, WorkflowExecution, Workspace
from sqlalchemy import Date, Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_workspace, get_db
from app.schemas.analytics import AnalyticsOverview, DashboardMetrics, TimeseriesPoint

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard", response_model=DashboardMetrics)
async def dashboard_metrics(
    workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> DashboardMetrics:
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    workflow_count = (
        await db.execute(select(func.count()).select_from(Workflow).where(Workflow.workspace_id == workspace.id))
    ).scalar_one()

    events_today = (
        await db.execute(
            select(func.count()).select_from(Event).where(Event.workspace_id == workspace.id, Event.created_at >= today_start)
        )
    ).scalar_one()

    tokens_today = (
        await db.execute(
            select(func.coalesce(func.sum(WorkflowExecution.tokens_used), 0)).where(
                WorkflowExecution.workspace_id == workspace.id, WorkflowExecution.created_at >= today_start
            )
        )
    ).scalar_one()

    avg_latency = (
        await db.execute(
            select(func.coalesce(func.avg(WorkflowExecution.latency_ms), 0)).where(
                WorkflowExecution.workspace_id == workspace.id, WorkflowExecution.latency_ms.is_not(None)
            )
        )
    ).scalar_one()

    active_integrations = (
        await db.execute(
            select(func.count()).select_from(Integration).where(
                Integration.workspace_id == workspace.id, Integration.status == IntegrationStatus.CONNECTED
            )
        )
    ).scalar_one()

    total_exec = (
        await db.execute(select(func.count()).select_from(WorkflowExecution).where(WorkflowExecution.workspace_id == workspace.id))
    ).scalar_one()
    succeeded_exec = (
        await db.execute(
            select(func.count()).select_from(WorkflowExecution).where(
                WorkflowExecution.workspace_id == workspace.id, WorkflowExecution.status == ExecutionStatus.SUCCEEDED
            )
        )
    ).scalar_one()
    success_rate = round(succeeded_exec / total_exec, 3) if total_exec else 0.0

    return DashboardMetrics(
        workflow_count=workflow_count,
        events_today=events_today,
        tokens_consumed_today=int(tokens_today or 0),
        avg_latency_ms=round(float(avg_latency or 0), 1),
        active_integrations=active_integrations,
        success_rate=success_rate,
    )


@router.get("/overview", response_model=AnalyticsOverview)
async def analytics_overview(
    days: int = 14, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> AnalyticsOverview:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    day_col = cast(WorkflowExecution.created_at, Date)

    exec_rows = (
        await db.execute(
            select(day_col.label("day"), func.count())
            .where(WorkflowExecution.workspace_id == workspace.id, WorkflowExecution.created_at >= since)
            .group_by("day")
            .order_by("day")
        )
    ).all()
    executions_over_time = [TimeseriesPoint(label=str(d), value=c) for d, c in exec_rows]

    success_rows = (
        await db.execute(
            select(
                day_col.label("day"),
                func.avg(cast(WorkflowExecution.status == ExecutionStatus.SUCCEEDED, Integer)),
            )
            .where(WorkflowExecution.workspace_id == workspace.id, WorkflowExecution.created_at >= since)
            .group_by("day")
            .order_by("day")
        )
    ).all()
    success_rate_by_day = [TimeseriesPoint(label=str(d), value=round(float(v or 0), 3)) for d, v in success_rows]

    latency_rows = (
        await db.execute(
            select(day_col.label("day"), func.avg(WorkflowExecution.latency_ms))
            .where(
                WorkflowExecution.workspace_id == workspace.id,
                WorkflowExecution.created_at >= since,
                WorkflowExecution.latency_ms.is_not(None),
            )
            .group_by("day")
            .order_by("day")
        )
    ).all()
    latency_by_day = [TimeseriesPoint(label=str(d), value=round(float(v or 0), 1)) for d, v in latency_rows]

    model_rows = (
        await db.execute(
            select(Evaluation.model, func.count())
            .join(ExecutionStep, ExecutionStep.id == Evaluation.execution_step_id)
            .join(WorkflowExecution, WorkflowExecution.id == ExecutionStep.execution_id)
            .where(WorkflowExecution.workspace_id == workspace.id)
            .group_by(Evaluation.model)
        )
    ).all()
    model_usage = [TimeseriesPoint(label=m, value=c) for m, c in model_rows]

    tool_rows = (
        await db.execute(
            select(ExecutionStep.name, func.count())
            .join(WorkflowExecution, WorkflowExecution.id == ExecutionStep.execution_id)
            .where(WorkflowExecution.workspace_id == workspace.id, ExecutionStep.step_type == "tool_call")
            .group_by(ExecutionStep.name)
            .order_by(func.count().desc())
            .limit(10)
        )
    ).all()
    tool_usage = [TimeseriesPoint(label=n.replace("Tool: ", ""), value=c) for n, c in tool_rows]

    integration_rows = (
        await db.execute(
            select(Integration.provider, func.count())
            .where(Integration.workspace_id == workspace.id, Integration.status == IntegrationStatus.CONNECTED)
            .group_by(Integration.provider)
        )
    ).all()
    top_integrations = [TimeseriesPoint(label=p.value, value=c) for p, c in integration_rows]

    return AnalyticsOverview(
        executions_over_time=executions_over_time,
        model_usage=model_usage,
        latency_by_day=latency_by_day,
        success_rate_by_day=success_rate_by_day,
        tool_usage=tool_usage,
        top_integrations=top_integrations,
    )

from fastapi import APIRouter, Depends
from flowmind_db.models import Evaluation, ExecutionStep, WorkflowExecution, Workspace
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import Pagination, get_current_workspace, get_db
from app.schemas.common import Page
from app.schemas.evaluation import EvaluationOut

router = APIRouter(prefix="/evaluations", tags=["evaluations"])


def _workspace_scoped_stmt():
    return (
        select(Evaluation)
        .join(ExecutionStep, ExecutionStep.id == Evaluation.execution_step_id)
        .join(WorkflowExecution, WorkflowExecution.id == ExecutionStep.execution_id)
    )


@router.get("", response_model=Page[EvaluationOut])
async def list_evaluations(
    page: int = 1, page_size: int = 20, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> Page[EvaluationOut]:
    pagination = Pagination(page, page_size)
    stmt = _workspace_scoped_stmt().where(WorkflowExecution.workspace_id == workspace.id)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    stmt = stmt.order_by(Evaluation.created_at.desc()).offset(pagination.offset).limit(pagination.page_size)
    items = (await db.execute(stmt)).scalars().all()
    return Page(items=[EvaluationOut.model_validate(e) for e in items], total=total, page=pagination.page, page_size=pagination.page_size)


@router.get("/summary")
async def evaluations_summary(
    workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> dict:
    stmt = _workspace_scoped_stmt().where(WorkflowExecution.workspace_id == workspace.id)
    rows = (await db.execute(stmt)).scalars().all()
    if not rows:
        return {
            "count": 0, "avg_groundedness": 0, "avg_relevance": 0, "avg_faithfulness": 0,
            "avg_tool_accuracy": 0, "avg_confidence": 0, "avg_latency_ms": 0, "total_cost_usd": 0,
        }
    count = len(rows)
    return {
        "count": count,
        "avg_groundedness": round(sum(r.groundedness for r in rows) / count, 3),
        "avg_relevance": round(sum(r.relevance for r in rows) / count, 3),
        "avg_faithfulness": round(sum(r.faithfulness for r in rows) / count, 3),
        "avg_tool_accuracy": round(sum(r.tool_accuracy for r in rows) / count, 3),
        "avg_confidence": round(sum(r.confidence for r in rows) / count, 3),
        "avg_latency_ms": round(sum(r.latency_ms for r in rows) / count, 1),
        "total_cost_usd": round(sum(r.estimated_cost_usd for r in rows), 6),
    }

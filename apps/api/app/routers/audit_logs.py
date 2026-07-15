from fastapi import APIRouter, Depends
from flowmind_db.models import AuditLog, Workspace
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import Pagination, get_current_workspace, get_db
from app.schemas.audit import AuditLogOut
from app.schemas.common import Page

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


@router.get("", response_model=Page[AuditLogOut])
async def list_audit_logs(
    page: int = 1, page_size: int = 30, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> Page[AuditLogOut]:
    pagination = Pagination(page, page_size)
    stmt = select(AuditLog).where(AuditLog.workspace_id == workspace.id)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    stmt = stmt.order_by(AuditLog.created_at.desc()).offset(pagination.offset).limit(pagination.page_size)
    items = (await db.execute(stmt)).scalars().all()
    return Page(items=[AuditLogOut.model_validate(a) for a in items], total=total, page=pagination.page, page_size=pagination.page_size)

from fastapi import APIRouter, Depends
from flowmind_db.models import Event, Workspace
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import Pagination, get_current_workspace, get_db
from app.schemas.common import Page
from app.schemas.event import EventOut

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=Page[EventOut])
async def list_events(
    type_filter: str | None = None,
    entity_type: str | None = None,
    page: int = 1,
    page_size: int = 30,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> Page[EventOut]:
    pagination = Pagination(page, page_size)
    stmt = select(Event).where(Event.workspace_id == workspace.id)
    if type_filter:
        stmt = stmt.where(Event.type == type_filter)
    if entity_type:
        stmt = stmt.where(Event.entity_type == entity_type)
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    stmt = stmt.order_by(Event.created_at.desc()).offset(pagination.offset).limit(pagination.page_size)
    items = (await db.execute(stmt)).scalars().all()
    return Page(items=[EventOut.model_validate(e) for e in items], total=total, page=pagination.page, page_size=pagination.page_size)

"""Celery worker entry point.

Run with: celery -A app.worker worker --loglevel=info
The task opens its own DB session (workers are separate processes from the
API) and drives the same `run_workflow` engine the API would run inline.

Each task gets its own engine+dispose cycle rather than reusing
flowmind_db's process-wide cached engine: asyncpg connections are bound to
the event loop that created them, but `asyncio.run()` spins up a brand-new
loop per task, so a cached engine from a prior task fails on the second
invocation ("attached to a different loop"). A fresh engine per task avoids
that at the cost of reconnecting each time — an acceptable trade for a
Celery worker."""
from __future__ import annotations

import asyncio
import uuid

from celery import Celery
from flowmind_db.base import get_database_url
from flowmind_db.models import Workflow, WorkflowExecution
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "flowmind",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.update(task_serializer="json", accept_content=["json"], result_serializer="json", timezone="UTC")


async def _run_execution(execution_id: str) -> None:
    from app.services.workflow_engine import run_workflow  # local import avoids a circular import with routers

    engine = create_async_engine(get_database_url(), pool_pre_ping=True)
    factory = async_sessionmaker(bind=engine, expire_on_commit=False)
    try:
        async with factory() as db:
            execution = await db.get(WorkflowExecution, uuid.UUID(execution_id))
            if execution is None:
                return
            workflow = await db.get(Workflow, execution.workflow_id)
            if workflow is None:
                return
            await run_workflow(db, workflow, execution)
    finally:
        await engine.dispose()


@celery_app.task(name="flowmind.execute_workflow")
def execute_workflow_task(execution_id: str) -> str:
    asyncio.run(_run_execution(execution_id))
    return execution_id

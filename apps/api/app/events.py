from __future__ import annotations

import uuid
from typing import Any

from flowmind_db.enums import EventType
from flowmind_db.models import Event
from sqlalchemy.ext.asyncio import AsyncSession


async def emit_event(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    type: EventType,
    source: str,
    payload: dict[str, Any] | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
) -> Event:
    """Appends a row to the event log. Does not commit — caller controls the
    transaction boundary so this can be batched with the triggering write."""
    event = Event(
        workspace_id=workspace_id,
        type=type,
        source=source,
        payload=payload or {},
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
    )
    db.add(event)
    await db.flush()
    return event

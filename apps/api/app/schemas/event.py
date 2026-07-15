import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: str
    source: str
    entity_type: str | None
    entity_id: uuid.UUID | None
    payload: dict
    created_at: datetime

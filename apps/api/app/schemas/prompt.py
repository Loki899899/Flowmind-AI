import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PromptVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version_number: int
    content: str
    change_note: str | None
    created_at: datetime


class PromptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    agent_role: str | None
    tags: list[str]
    current_version_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class PromptDetailOut(PromptOut):
    versions: list[PromptVersionOut]


class PromptCreate(BaseModel):
    name: str
    description: str | None = None
    agent_role: str | None = None
    tags: list[str] = []
    content: str


class PromptVersionCreate(BaseModel):
    content: str
    change_note: str | None = None


class PromptRollbackRequest(BaseModel):
    version_id: uuid.UUID

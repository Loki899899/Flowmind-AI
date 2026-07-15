import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class IntegrationCreate(BaseModel):
    provider: str
    name: str
    config: dict = {}


class IntegrationUpdate(BaseModel):
    name: str | None = None
    config: dict | None = None


class IntegrationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    name: str
    status: str
    config: dict
    supported_tools: list[str]
    webhook_url: str | None = None
    last_connected_at: str | None = None
    last_error: str | None = None
    created_at: datetime
    updated_at: datetime


class TestConnectionResult(BaseModel):
    success: bool
    latency_ms: int
    message: str

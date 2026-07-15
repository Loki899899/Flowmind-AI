import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ExecutionStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    node_key: str | None
    agent_role: str | None
    step_type: str
    name: str
    status: str
    input_data: dict | None
    output_data: dict | None
    error: str | None
    latency_ms: int | None
    tokens_used: int
    retry_count: int
    sequence: int
    started_at: str | None
    finished_at: str | None


class ExecutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workflow_id: uuid.UUID
    triggered_by: str
    status: str
    input_payload: dict
    output_payload: dict | None
    error: str | None
    latency_ms: int | None
    tokens_used: int
    cost_usd: float
    started_at: str | None
    finished_at: str | None
    created_at: datetime


class ExecutionDetailOut(ExecutionOut):
    steps: list[ExecutionStepOut]

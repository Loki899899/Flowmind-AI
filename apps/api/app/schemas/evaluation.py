import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EvaluationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    execution_step_id: uuid.UUID
    groundedness: float
    relevance: float
    faithfulness: float
    tool_accuracy: float
    confidence: float
    latency_ms: int
    estimated_cost_usd: float
    model: str
    notes: str | None
    created_at: datetime

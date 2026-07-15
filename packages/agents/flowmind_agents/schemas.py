"""Structured-output contracts exchanged between agent nodes."""
from pydantic import BaseModel, Field


class PlanOutput(BaseModel):
    steps: list[str] = Field(..., description="Ordered list of steps the pipeline will take")
    required_agents: list[str] = Field(..., description="Agent roles needed to fulfill the request")
    reasoning: str


class ClassificationOutput(BaseModel):
    category: str = Field(..., description="e.g. billing, bug, feature_request, complaint, general")
    priority: str = Field(..., description="low | medium | high | urgent")
    sentiment: str = Field(..., description="positive | neutral | negative")
    confidence: float = Field(..., ge=0, le=1)


class ReasoningOutput(BaseModel):
    analysis: str
    proposed_action: str
    needs_tools: bool
    candidate_tools: list[str] = Field(default_factory=list)


class ReviewOutput(BaseModel):
    approved: bool
    feedback: str
    groundedness: float = Field(..., ge=0, le=1)
    relevance: float = Field(..., ge=0, le=1)
    faithfulness: float = Field(..., ge=0, le=1)
    confidence: float = Field(..., ge=0, le=1)


class ResponseOutput(BaseModel):
    message: str
    channel: str = Field("email", description="email | slack | ticket_comment")
    summary: str

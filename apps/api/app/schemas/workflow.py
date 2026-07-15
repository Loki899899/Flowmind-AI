import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NodeIn(BaseModel):
    node_key: str
    type: str
    label: str
    position_x: float = 0.0
    position_y: float = 0.0
    config: dict = {}


class EdgeIn(BaseModel):
    source_node_key: str
    target_node_key: str
    source_handle: str | None = None
    target_handle: str | None = None
    label: str | None = None
    condition: dict | None = None


class NodeOut(NodeIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class EdgeOut(EdgeIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class WorkflowCreate(BaseModel):
    name: str
    description: str | None = None
    trigger_type: str = "manual"
    tags: list[str] = []


class WorkflowUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    status: str | None = None
    trigger_type: str | None = None
    tags: list[str] | None = None
    viewport: dict | None = None


class WorkflowGraphUpdate(BaseModel):
    nodes: list[NodeIn]
    edges: list[EdgeIn]
    viewport: dict = {}


class WorkflowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    status: str
    trigger_type: str
    version: int
    tags: list[str]
    viewport: dict
    created_at: datetime
    updated_at: datetime


class WorkflowDetailOut(WorkflowOut):
    nodes: list[NodeOut]
    edges: list[EdgeOut]


class WorkflowRunRequest(BaseModel):
    input_text: str
    input_payload: dict = {}

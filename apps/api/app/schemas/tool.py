from pydantic import BaseModel


class ToolOut(BaseModel):
    key: str
    name: str
    description: str
    category: str
    integration_provider: str | None
    parameters_schema: dict
    returns_schema: dict


class ToolInvokeRequest(BaseModel):
    arguments: dict = {}


class ToolInvokeResponse(BaseModel):
    result: dict
    latency_ms: int

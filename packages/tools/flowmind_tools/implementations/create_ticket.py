from typing import Literal

from pydantic import BaseModel, Field

from flowmind_tools.implementations._util import now_iso, stable_id
from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool


class CreateTicketParams(BaseModel):
    subject: str = Field(..., description="Short ticket summary")
    description: str = Field(..., description="Full ticket description / complaint body")
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    customer_email: str | None = None
    category: str | None = Field(None, description="e.g. billing, bug, feature_request")


class CreateTicketResult(BaseModel):
    ticket_id: str
    status: Literal["open"] = "open"
    priority: str
    url: str
    created_at: str


async def execute(params: CreateTicketParams, ctx: ToolContext) -> CreateTicketResult:
    ticket_id = stable_id("tkt", params.subject, params.description[:32])
    return CreateTicketResult(
        ticket_id=ticket_id,
        priority=params.priority,
        url=f"https://helpdesk.flowmind.local/tickets/{ticket_id}",
        created_at=now_iso(),
    )


TOOL = register_tool(
    ToolDefinition(
        key="create_ticket",
        name="Create Ticket",
        description="File a support ticket in the ticketing system (Jira/Zendesk-style) for a customer issue.",
        category="ticketing",
        integration_provider="jira",
        params_model=CreateTicketParams,
        returns_model=CreateTicketResult,
        executor=execute,
    )
)

from typing import Literal

import httpx
from pydantic import BaseModel, Field

from flowmind_tools.implementations._util import now_iso, stable_id
from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool

_ZENDESK_PRIORITY = {"low": "low", "medium": "normal", "high": "high", "urgent": "urgent"}


class CreateZendeskTicketParams(BaseModel):
    subject: str = Field(..., description="Short ticket summary")
    description: str = Field(..., description="Full ticket description / complaint body")
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    customer_email: str | None = None


class CreateZendeskTicketResult(BaseModel):
    ticket_id: str
    status: Literal["open"] = "open"
    priority: str
    url: str
    created_at: str
    live: bool = False  # True if this actually created a real Zendesk ticket


async def _create_real_ticket(config: dict, params: CreateZendeskTicketParams) -> tuple[str, str]:
    subdomain = config["subdomain"]
    payload = {
        "ticket": {
            "subject": params.subject,
            "comment": {"body": params.description},
            "priority": _ZENDESK_PRIORITY[params.priority],
        }
    }
    if params.customer_email:
        payload["ticket"]["requester"] = {"email": params.customer_email}

    async with httpx.AsyncClient(timeout=10) as client:
        res = await client.post(
            f"https://{subdomain}.zendesk.com/api/v2/tickets.json",
            auth=(f"{config['email']}/token", config["api_token"]),
            json=payload,
        )
        res.raise_for_status()
        ticket = res.json()["ticket"]
    return str(ticket["id"]), f"https://{subdomain}.zendesk.com/agent/tickets/{ticket['id']}"


async def execute(params: CreateZendeskTicketParams, ctx: ToolContext) -> CreateZendeskTicketResult:
    config = ctx.config_for("zendesk")
    live = False
    ticket_id = stable_id("tkt", params.subject, params.description[:32])
    url = f"https://helpdesk.flowmind.local/tickets/{ticket_id}"

    if config and config.get("subdomain") and config.get("email") and config.get("api_token"):
        # Real credentials configured — a failure here is genuine (bad
        # token, wrong subdomain), so let it raise instead of faking success.
        ticket_id, url = await _create_real_ticket(config, params)
        live = True

    return CreateZendeskTicketResult(
        ticket_id=ticket_id,
        priority=params.priority,
        url=url,
        created_at=now_iso(),
        live=live,
    )


TOOL = register_tool(
    ToolDefinition(
        key="create_zendesk_ticket",
        name="Create Zendesk Ticket",
        description="File a support ticket as a real Zendesk ticket.",
        category="ticketing",
        integration_provider="zendesk",
        params_model=CreateZendeskTicketParams,
        returns_model=CreateZendeskTicketResult,
        executor=execute,
    )
)

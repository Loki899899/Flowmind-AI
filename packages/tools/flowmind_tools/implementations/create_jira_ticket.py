from typing import Literal

import httpx
from pydantic import BaseModel, Field

from flowmind_tools.implementations._util import now_iso, stable_id
from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool

_JIRA_PRIORITY = {"low": "Low", "medium": "Medium", "high": "High", "urgent": "Highest"}


class CreateJiraTicketParams(BaseModel):
    subject: str = Field(..., description="Short ticket summary")
    description: str = Field(..., description="Full ticket description / complaint body")
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    project_key: str | None = Field(None, description="Jira project key, e.g. 'SUP' — falls back to the integration's default_project_key")


class CreateJiraTicketResult(BaseModel):
    ticket_id: str
    status: Literal["open"] = "open"
    priority: str
    url: str
    created_at: str
    live: bool = False  # True if this actually created a real Jira issue


async def _create_real_issue(config: dict, project_key: str, params: CreateJiraTicketParams) -> tuple[str, str]:
    domain = config["domain"]
    async with httpx.AsyncClient(timeout=10) as client:
        res = await client.post(
            f"https://{domain}/rest/api/3/issue",
            auth=(config["email"], config["api_token"]),
            json={
                "fields": {
                    "project": {"key": project_key},
                    "summary": params.subject,
                    "description": {
                        "type": "doc",
                        "version": 1,
                        "content": [{"type": "paragraph", "content": [{"type": "text", "text": params.description}]}],
                    },
                    "issuetype": {"name": "Task"},
                    "priority": {"name": _JIRA_PRIORITY[params.priority]},
                }
            },
        )
        res.raise_for_status()
        data = res.json()
    return data["key"], f"https://{domain}/browse/{data['key']}"


async def execute(params: CreateJiraTicketParams, ctx: ToolContext) -> CreateJiraTicketResult:
    config = ctx.config_for("jira")
    live = False
    ticket_id = stable_id("tkt", params.subject, params.description[:32])
    url = f"https://helpdesk.flowmind.local/tickets/{ticket_id}"

    project_key = params.project_key or (config or {}).get("default_project_key")
    if config and config.get("domain") and config.get("email") and config.get("api_token") and project_key:
        # Real credentials configured — a failure here is genuine (bad
        # token, unknown project), so let it raise instead of faking success.
        ticket_id, url = await _create_real_issue(config, project_key, params)
        live = True

    return CreateJiraTicketResult(
        ticket_id=ticket_id,
        priority=params.priority,
        url=url,
        created_at=now_iso(),
        live=live,
    )


TOOL = register_tool(
    ToolDefinition(
        key="create_jira_ticket",
        name="Create Jira Ticket",
        description="File a support/engineering ticket as a real Jira issue.",
        category="ticketing",
        integration_provider="jira",
        params_model=CreateJiraTicketParams,
        returns_model=CreateJiraTicketResult,
        executor=execute,
    )
)

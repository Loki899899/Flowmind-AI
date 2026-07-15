import httpx
from pydantic import BaseModel

from flowmind_tools.implementations._util import now_iso, stable_id
from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool


class SendSlackMessageParams(BaseModel):
    text: str
    channel: str | None = None  # cosmetic only — incoming webhooks post to whatever channel they were bound to in Slack


class SendSlackMessageResult(BaseModel):
    message_id: str
    channel: str | None
    text: str
    status: str
    posted_at: str
    live: bool = False  # True if this actually posted via a real Slack incoming webhook


async def _post_to_slack_webhook(webhook_url: str, text: str) -> None:
    async with httpx.AsyncClient(timeout=10) as client:
        res = await client.post(webhook_url, json={"text": text})
        res.raise_for_status()


async def execute(params: SendSlackMessageParams, ctx: ToolContext) -> SendSlackMessageResult:
    config = ctx.config_for("slack")
    live = False
    if config and config.get("webhook_url"):
        # A configured webhook that fails (bad URL, revoked) is a genuine
        # error — let it raise rather than reporting a fake "posted".
        await _post_to_slack_webhook(config["webhook_url"], params.text)
        live = True

    return SendSlackMessageResult(
        message_id=stable_id("slk", params.text[:32]),
        channel=params.channel,
        text=params.text,
        status="posted",
        posted_at=now_iso(),
        live=live,
    )


TOOL = register_tool(
    ToolDefinition(
        key="send_slack_message",
        name="Send Slack Message",
        description="Post a notification message to a Slack channel via an incoming webhook.",
        category="notification",
        integration_provider="slack",
        params_model=SendSlackMessageParams,
        returns_model=SendSlackMessageResult,
        executor=execute,
    )
)

import asyncio
import smtplib
from email.message import EmailMessage

from pydantic import BaseModel, Field

from flowmind_tools.implementations._util import now_iso, stable_id
from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool


class SendEmailParams(BaseModel):
    to: str
    subject: str
    body: str
    cc: list[str] = Field(default_factory=list)


class SendEmailResult(BaseModel):
    message_id: str
    to: str
    subject: str
    status: str
    sent_at: str
    live: bool = False  # True if this actually left the server via real Gmail SMTP


def _send_via_gmail_smtp(config: dict, params: SendEmailParams) -> None:
    """Blocking — run via asyncio.to_thread. Uses a Google App Password
    (requires 2FA enabled on the account), not full OAuth2."""
    msg = EmailMessage()
    msg["From"] = config["email"]
    msg["To"] = params.to
    if params.cc:
        msg["Cc"] = ", ".join(params.cc)
    msg["Subject"] = params.subject
    msg.set_content(params.body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as smtp:
        smtp.login(config["email"], config["app_password"])
        smtp.send_message(msg)


async def execute(params: SendEmailParams, ctx: ToolContext) -> SendEmailResult:
    config = ctx.config_for("gmail")
    live = False
    if config and config.get("email") and config.get("app_password"):
        # Real credentials are configured — a send failure here is a genuine
        # error (bad password, network down), not a demo fallback. Let it
        # raise rather than silently reporting a fake "sent".
        await asyncio.to_thread(_send_via_gmail_smtp, config, params)
        live = True

    return SendEmailResult(
        message_id=stable_id("msg", params.to, params.subject),
        to=params.to,
        subject=params.subject,
        status="sent",
        sent_at=now_iso(),
        live=live,
    )


TOOL = register_tool(
    ToolDefinition(
        key="send_email",
        name="Send Email",
        description="Send a transactional or reply email via the connected email provider (Gmail-style).",
        category="email",
        integration_provider="gmail",
        params_model=SendEmailParams,
        returns_model=SendEmailResult,
        executor=execute,
    )
)

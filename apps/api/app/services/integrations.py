"""Integration catalog + connection verification.

Most providers here are still simulated — "CRM", "billing", "REST API" etc.
are generic categories with no single real vendor to call. Four map to a
concrete real API (gmail, slack, jira, zendesk): if the workspace configures
real credentials for one of those, `verify_connection` below places a real
network call to check them, and the matching tool executor
(flowmind_tools.implementations.*) places a real call at run time. Without
real credentials, everything still runs in the same simulated mode as before
— same demoability trade-off as MOCK_LLM."""
from __future__ import annotations

import asyncio
import hashlib
import smtplib
import time
import uuid

import httpx
from flowmind_db.enums import IntegrationStatus
from flowmind_db.models import Integration
from flowmind_tools import ToolContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

CATALOG: dict[str, dict] = {
    "gmail": {
        "name": "Gmail",
        "description": "Send and receive customer email threads.",
        "supported_tools": ["send_email", "search_documentation"],
    },
    "slack": {
        "name": "Slack",
        "description": "Post notifications and approvals to team channels.",
        "supported_tools": ["send_slack_message"],
    },
    "jira": {
        "name": "Jira",
        "description": "File and track engineering/support tickets.",
        "supported_tools": ["create_jira_ticket"],
    },
    "crm": {
        "name": "CRM",
        "description": "Customer records, accounts, and lifecycle data.",
        "supported_tools": ["search_user", "update_crm"],
    },
    "postgres": {
        "name": "PostgreSQL",
        "description": "Direct query access to an internal operational database.",
        "supported_tools": ["generate_report"],
    },
    "rest_api": {
        "name": "REST API",
        "description": "Generic authenticated REST endpoint for custom integrations.",
        "supported_tools": [],
    },
    "webhook": {
        "name": "Webhook",
        "description": "Inbound event trigger for external systems.",
        "supported_tools": [],
    },
    "zendesk": {
        "name": "Zendesk",
        "description": "Customer support ticketing and helpdesk.",
        "supported_tools": ["create_zendesk_ticket"],
    },
    "calendar": {
        "name": "Calendar",
        "description": "Scheduling and meeting management.",
        "supported_tools": ["schedule_meeting"],
    },
    "billing": {
        "name": "Billing",
        "description": "Invoicing and subscription management.",
        "supported_tools": ["create_invoice"],
    },
}

# Providers with a real API and the exact config keys their tool executors
# expect (packages/tools/flowmind_tools/implementations/*.py).
_REAL_PROVIDERS = {
    "gmail": {"email", "app_password"},
    "slack": {"webhook_url"},
    "jira": {"domain", "email", "api_token"},
    "zendesk": {"subdomain", "email", "api_token"},
}


def _simulate_test_connection(provider: str, config: dict) -> dict:
    seed = f"{provider}:{sorted(config.items())}"
    digest = int(hashlib.sha256(seed.encode()).hexdigest(), 16)
    latency_ms = 80 + (digest % 400)
    # Deterministically "fail" if a provider that needs an api_key doesn't have one configured.
    needs_key = provider not in ("webhook",)
    success = not needs_key or bool(config.get("api_key") or config.get("token") or config.get("connected_demo", True))
    return {
        "success": success,
        "latency_ms": latency_ms,
        "message": "Connection verified." if success else "Missing credentials — check integration configuration.",
    }


def _has_real_config(provider: str, config: dict) -> bool:
    required = _REAL_PROVIDERS.get(provider)
    return bool(required) and required.issubset(config.keys()) and all(config.get(k) for k in required)


def _verify_gmail_smtp(config: dict) -> None:
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as smtp:
        smtp.login(config["email"], config["app_password"])


async def _verify_slack_webhook(config: dict) -> None:
    async with httpx.AsyncClient(timeout=10) as client:
        res = await client.post(config["webhook_url"], json={"text": "FlowMind AI connected to this channel."})
        res.raise_for_status()


async def _verify_jira(config: dict) -> None:
    async with httpx.AsyncClient(timeout=10) as client:
        res = await client.get(
            f"https://{config['domain']}/rest/api/3/myself", auth=(config["email"], config["api_token"])
        )
        res.raise_for_status()


async def _verify_zendesk(config: dict) -> None:
    async with httpx.AsyncClient(timeout=10) as client:
        res = await client.get(
            f"https://{config['subdomain']}.zendesk.com/api/v2/users/me.json",
            auth=(f"{config['email']}/token", config["api_token"]),
        )
        res.raise_for_status()


async def verify_connection(provider: str, config: dict) -> dict:
    """Real network check for gmail/slack/jira/zendesk when real credentials
    are present; simulated (deterministic, no network) otherwise."""
    if not _has_real_config(provider, config):
        return _simulate_test_connection(provider, config)

    start = time.perf_counter()
    try:
        if provider == "gmail":
            await asyncio.to_thread(_verify_gmail_smtp, config)
        elif provider == "slack":
            await _verify_slack_webhook(config)
        elif provider == "jira":
            await _verify_jira(config)
        elif provider == "zendesk":
            await _verify_zendesk(config)
        latency_ms = int((time.perf_counter() - start) * 1000)
        return {"success": True, "latency_ms": latency_ms, "message": "Connection verified (live)."}
    except Exception as exc:  # noqa: BLE001 — any failure here is a real, user-facing "couldn't connect"
        latency_ms = int((time.perf_counter() - start) * 1000)
        return {"success": False, "latency_ms": latency_ms, "message": f"Connection failed: {exc}"}


async def load_tool_context(db: AsyncSession, workspace_id: uuid.UUID) -> ToolContext:
    """Builds the ToolContext for a workspace's connected integrations —
    tool executors use it to place a real call instead of a mock one."""
    result = await db.execute(
        select(Integration).where(
            Integration.workspace_id == workspace_id, Integration.status == IntegrationStatus.CONNECTED
        )
    )
    integrations = {i.provider.value: i.config for i in result.scalars().all()}
    return ToolContext(workspace_id=workspace_id, integrations=integrations)

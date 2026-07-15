"""Seeds a demo workspace with connected integrations, an ingested knowledge
base, the default agent prompts, and two sample workflows (one of which is
run inline so the Execution Viewer / Analytics / Evaluations pages have real
data on first load).

Run with: python -m app.seed
"""
from __future__ import annotations

import asyncio
import glob
import os

from flowmind_agents.prompts import DEFAULT_PROMPTS
from flowmind_db import get_engine, get_session_factory
from flowmind_db.base import Base
from flowmind_db.enums import IntegrationStatus, UserRole, WorkflowStatus
from flowmind_db.models import (
    Integration,
    Prompt,
    PromptVersion,
    Tool as ToolRow,
    User,
    Workflow,
    WorkflowEdge,
    WorkflowNode,
    Workspace,
    WorkspaceMember,
)
from flowmind_tools import list_tools
from sqlalchemy import select

from app.security import hash_password
from app.services import rag
from app.services.integrations import CATALOG
from app.services.workflow_engine import run_workflow

DEMO_EMAIL = "admin@flowmind.ai"
DEMO_PASSWORD = "FlowMind123!"
KB_DIR = os.path.join(os.path.dirname(__file__), "kb")


async def _seed_knowledge_base(db, workspace_id) -> None:
    for path in sorted(glob.glob(os.path.join(KB_DIR, "*.md"))):
        title = os.path.splitext(os.path.basename(path))[0].replace("-", " ").title()
        with open(path, encoding="utf-8") as f:
            content = f.read()
        await rag.ingest_document(db, workspace_id=workspace_id, title=title, content=content, source_path=path)
    await db.commit()


async def _seed_prompts(db, workspace_id) -> None:
    for agent_role, content in DEFAULT_PROMPTS.items():
        prompt = Prompt(
            workspace_id=workspace_id,
            name=f"{agent_role.replace('_', ' ').title()} — default",
            description=f"Default system prompt for the {agent_role.replace('_', ' ')} agent.",
            agent_role=agent_role,
            tags=["default", "agent"],
        )
        db.add(prompt)
        await db.flush()
        version = PromptVersion(prompt_id=prompt.id, version_number=1, content=content, change_note="Initial version")
        db.add(version)
        await db.flush()
        prompt.current_version_id = version.id
    await db.commit()


async def _seed_tool_rows(db, workspace_id) -> None:
    for t in list_tools():
        db.add(
            ToolRow(
                workspace_id=workspace_id,
                key=t.key,
                name=t.name,
                description=t.description,
                category=t.category,
                integration_provider=t.integration_provider,
                parameters_schema=t.parameters_schema,
                returns_schema=t.returns_schema,
            )
        )
    await db.commit()


async def _seed_integrations(db, workspace_id) -> dict[str, Integration]:
    created = {}
    for provider, meta in CATALOG.items():
        integration = Integration(
            workspace_id=workspace_id,
            provider=provider,
            name=meta["name"],
            status=IntegrationStatus.CONNECTED,
            config={"connected_demo": True},
            supported_tools=meta["supported_tools"],
            webhook_url=f"/api/webhooks/{workspace_id}/demo-{provider}",
            webhook_secret="demo-secret",
            last_connected_at="2026-07-01T00:00:00+00:00",
        )
        db.add(integration)
        created[provider] = integration
    await db.commit()
    return created


async def _seed_workflows(db, workspace, user) -> list[Workflow]:
    triage = Workflow(
        workspace_id=workspace.id,
        created_by_id=user.id,
        name="Customer Complaint Triage",
        description="Webhook-triggered complaint handling through the full 7-agent pipeline, then Slack + email notification.",
        status=WorkflowStatus.ACTIVE,
        trigger_type="webhook",
        tags=["support", "featured"],
        viewport={"x": 0, "y": 0, "zoom": 0.85},
    )
    db.add(triage)
    await db.flush()
    nodes = [
        WorkflowNode(workflow_id=triage.id, node_key="trigger_1", type="trigger", label="Webhook Trigger", position_x=0, position_y=150, config={}),
        WorkflowNode(workflow_id=triage.id, node_key="llm_1", type="llm", label="Agent Pipeline", position_x=280, position_y=150, config={"input_template": "{{input.text}}", "max_retries": 2}),
        WorkflowNode(workflow_id=triage.id, node_key="slack_1", type="slack", label="Notify #support", position_x=560, position_y=40, config={"channel": "#support", "message": "New complaint handled: {{llm_1.final_response.summary}}"}),
        WorkflowNode(workflow_id=triage.id, node_key="email_1", type="email", label="Email Customer", position_x=560, position_y=260, config={"arguments": {"to": "{{input.payload.email}}", "subject": "We're on it", "body": "{{llm_1.final_response.message}}"}}),
        WorkflowNode(workflow_id=triage.id, node_key="output_1", type="output", label="Output", position_x=840, position_y=150, config={}),
    ]
    for n in nodes:
        db.add(n)
    edges = [
        WorkflowEdge(workflow_id=triage.id, source_node_key="trigger_1", target_node_key="llm_1"),
        WorkflowEdge(workflow_id=triage.id, source_node_key="llm_1", target_node_key="slack_1"),
        WorkflowEdge(workflow_id=triage.id, source_node_key="llm_1", target_node_key="email_1"),
        WorkflowEdge(workflow_id=triage.id, source_node_key="slack_1", target_node_key="output_1"),
        WorkflowEdge(workflow_id=triage.id, source_node_key="email_1", target_node_key="output_1"),
    ]
    for e in edges:
        db.add(e)

    approval = Workflow(
        workspace_id=workspace.id,
        created_by_id=user.id,
        name="High-Value Refund Approval",
        description="Demonstrates Condition, Human Approval, Delay, and Tool nodes for refunds over $500.",
        status=WorkflowStatus.ACTIVE,
        trigger_type="manual",
        tags=["billing", "approval-required"],
        viewport={"x": 0, "y": 0, "zoom": 0.85},
    )
    db.add(approval)
    await db.flush()
    a_nodes = [
        WorkflowNode(workflow_id=approval.id, node_key="trigger_1", type="trigger", label="Manual Trigger", position_x=0, position_y=150, config={}),
        WorkflowNode(workflow_id=approval.id, node_key="condition_1", type="condition", label="Amount > $500?", position_x=280, position_y=150, config={"condition": {"field": "input.payload.amount", "op": "gt", "value": 500}}),
        WorkflowNode(workflow_id=approval.id, node_key="approval_1", type="human_approval", label="Manager Approval", position_x=560, position_y=40, config={}),
        WorkflowNode(workflow_id=approval.id, node_key="delay_1", type="delay", label="Cool-down", position_x=560, position_y=260, config={"seconds": 1}),
        WorkflowNode(workflow_id=approval.id, node_key="invoice_1", type="tool", label="Issue Refund", position_x=840, position_y=150, config={"tool_key": "create_invoice", "arguments": {"customer_email": "{{input.payload.email}}", "line_items": [{"description": "Refund adjustment", "quantity": 1, "unit_price_usd": -50.0}]}}),
        WorkflowNode(workflow_id=approval.id, node_key="output_1", type="output", label="Output", position_x=1120, position_y=150, config={}),
    ]
    for n in a_nodes:
        db.add(n)
    a_edges = [
        WorkflowEdge(workflow_id=approval.id, source_node_key="trigger_1", target_node_key="condition_1"),
        WorkflowEdge(workflow_id=approval.id, source_node_key="condition_1", target_node_key="approval_1", label="true", condition={"branch": "true"}),
        WorkflowEdge(workflow_id=approval.id, source_node_key="condition_1", target_node_key="delay_1", label="false", condition={"branch": "false"}),
        WorkflowEdge(workflow_id=approval.id, source_node_key="approval_1", target_node_key="invoice_1"),
        WorkflowEdge(workflow_id=approval.id, source_node_key="delay_1", target_node_key="invoice_1"),
        WorkflowEdge(workflow_id=approval.id, source_node_key="invoice_1", target_node_key="output_1"),
    ]
    for e in a_edges:
        db.add(e)

    await db.commit()
    await db.refresh(triage)
    await db.refresh(approval)
    return [triage, approval]


async def _run_sample_execution(db, workflow) -> None:
    from flowmind_db.enums import ExecutionStatus
    from flowmind_db.models import WorkflowExecution

    execution = WorkflowExecution(
        workflow_id=workflow.id,
        workspace_id=workflow.workspace_id,
        triggered_by="seed",
        status=ExecutionStatus.QUEUED,
        input_payload={
            "input_text": (
                "Customer is furious: my invoice was charged twice this month, "
                "please refund urgently! contact: jane.doe@acme.com"
            ),
            "email": "jane.doe@acme.com",
        },
    )
    db.add(execution)
    await db.commit()
    await db.refresh(execution)
    await run_workflow(db, workflow, execution)


async def main() -> None:
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = get_session_factory()
    async with factory() as db:
        existing = (await db.execute(select(User).where(User.email == DEMO_EMAIL))).scalar_one_or_none()
        if existing is not None:
            print(f"Demo user {DEMO_EMAIL} already exists — skipping seed.")
            return

        user = User(email=DEMO_EMAIL, hashed_password=hash_password(DEMO_PASSWORD), full_name="Alex Morgan")
        db.add(user)
        await db.flush()

        workspace = Workspace(name="FlowMind Demo", slug="flowmind-demo", plan="enterprise")
        db.add(workspace)
        await db.flush()
        db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=UserRole.OWNER))
        await db.commit()

        print("Seeding knowledge base...")
        await _seed_knowledge_base(db, workspace.id)
        print("Seeding prompts...")
        await _seed_prompts(db, workspace.id)
        print("Seeding tool registry rows...")
        await _seed_tool_rows(db, workspace.id)
        print("Seeding integrations...")
        await _seed_integrations(db, workspace.id)
        print("Seeding workflows...")
        workflows = await _seed_workflows(db, workspace, user)
        print("Running a sample execution end to end...")
        await _run_sample_execution(db, workflows[0])

    print(f"\nDone. Log in with {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    asyncio.run(main())

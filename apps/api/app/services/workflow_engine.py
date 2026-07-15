"""Executes a Workflow's node graph.

Nodes run in topological order over the React-Flow edge list. Condition
nodes gate their downstream branch by tagging `branch:<node_key>` in the
shared run context; edges whose `condition.branch` (or label) doesn't match
are treated as not-taken and their target is marked SKIPPED. Human-approval
nodes pause the run — `execution.output_payload["_approved"]` /
`["_skipped"]` persist enough state for `resume_workflow` to continue without
re-running already-completed nodes.

Loop nodes are intentionally simplified: they report the iteration count and
expose the first item as `loop_item` rather than re-executing the downstream
subgraph N times — full sub-DAG loop execution is out of scope for this
build (see README "Future improvements").
"""
from __future__ import annotations

import asyncio
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any

from flowmind_agents import LLMClient
from flowmind_agents.runner import stream_run
from flowmind_db.enums import EventType, ExecutionStatus, NodeType, StepStatus
from flowmind_db.models import Evaluation, ExecutionStep, Workflow, WorkflowExecution
from flowmind_tools import ToolContext, get_tool
from sqlalchemy.ext.asyncio import AsyncSession

from app.events import emit_event
from app.services import rag
from app.services.integrations import load_tool_context
from app.services.templating import render, resolve_path

_TOOL_EVENT_MAP = {
    "create_ticket": EventType.TICKET_CREATED,
    "create_jira_ticket": EventType.TICKET_CREATED,
    "create_zendesk_ticket": EventType.TICKET_CREATED,
    "send_email": EventType.EMAIL_SENT,
    "update_crm": EventType.CRM_UPDATED,
    # send_slack_message has no matching EventType (would need a Postgres
    # enum migration for one new value) — its send/fail outcome is still
    # fully visible on the execution step's own output (incl. "live": bool).
}

_TOKEN_COST_PER_TOKEN = 0.000002


def evaluate_condition(condition: dict, context: dict) -> bool:
    field = condition.get("field", "")
    op = condition.get("op", "eq")
    expected = condition.get("value")
    actual = resolve_path(field, context)
    if op == "eq":
        return actual == expected
    if op == "neq":
        return actual != expected
    if op == "contains":
        return expected in actual if actual is not None else False
    if op in ("gt", "gte", "lt", "lte"):
        try:
            a, e = float(actual), float(expected)
        except (TypeError, ValueError):
            return False
        return {"gt": a > e, "gte": a >= e, "lt": a < e, "lte": a <= e}[op]
    return False


def _topo_order(node_keys: list[str], edges: list) -> list[str]:
    outgoing: dict[str, list] = defaultdict(list)
    indegree: dict[str, int] = {k: 0 for k in node_keys}
    for e in edges:
        outgoing[e.source_node_key].append(e)
        if e.target_node_key in indegree:
            indegree[e.target_node_key] += 1

    queue = deque([k for k in node_keys if indegree[k] == 0])
    order: list[str] = []
    while queue:
        k = queue.popleft()
        order.append(k)
        for e in outgoing.get(k, []):
            indegree[e.target_node_key] -= 1
            if indegree[e.target_node_key] == 0:
                queue.append(e.target_node_key)
    order.extend(k for k in node_keys if k not in order)  # cycles: append remainder as-is
    return order


def _edge_blocked(edge, context: dict, skip_targets: set[str]) -> bool:
    if edge.source_node_key in skip_targets:
        return True
    branch = context.get(f"branch:{edge.source_node_key}")
    if branch is not None:
        edge_branch = (edge.condition or {}).get("branch") or (edge.label or "").lower()
        if edge_branch in ("true", "false") and edge_branch != branch:
            return True
    return False


async def _execute_node(
    db: AsyncSession,
    execution: WorkflowExecution,
    node,
    context: dict,
    sequence_box: list[int],
    tool_ctx: ToolContext,
) -> tuple[dict, int, StepStatus, str | None, int]:
    """Returns (output, tokens_used, status, error, latency_ms)."""
    start = time.perf_counter()
    try:
        if node.type in (NodeType.TRIGGER, NodeType.WEBHOOK):
            output = dict(context["input"]["payload"])
            tokens = 0

        elif node.type == NodeType.LLM:
            from app.context import current_workspace_id

            workspace_id = str(execution.workspace_id)

            async def retriever_fn(query: str, ws_id: str, top_k: int) -> list[dict]:
                return await rag.search(db, workspace_id=uuid.UUID(ws_id), query=query, top_k=top_k)

            input_text = render(node.config.get("input_template", "{{input.text}}"), context)
            llm = LLMClient(model=node.config.get("model"))
            tokens = 0
            final_state: dict[str, Any] = {}
            reviewer_step_id = None
            review_payload: dict | None = None
            # search_documentation is a globally-registered tool with no workspace
            # param — stash the active workspace here so its backend (wired in
            # apps/api/app/main.py) knows which knowledge base to query.
            ctx_token = current_workspace_id.set(workspace_id)
            try:
                async for item in stream_run(
                    workspace_id=workspace_id,
                    input_text=str(input_text),
                    llm=llm,
                    retriever_fn=retriever_fn,
                    max_retries=int(node.config.get("max_retries", 2)),
                ):
                    if "__final__" in item:
                        final_state = item["__final__"]
                        continue
                    event = item
                    sub_step = ExecutionStep(
                        execution_id=execution.id,
                        node_key=node.node_key,
                        agent_role=event["agent_role"],
                        step_type="tool_call" if event["name"].startswith("Tool:") else "agent",
                        name=event["name"],
                        status=StepStatus.SUCCEEDED if event["status"] == "succeeded" else StepStatus.FAILED,
                        input_data=event["input"],
                        output_data=event["output"],
                        latency_ms=event["latency_ms"],
                        tokens_used=event["tokens_used"],
                        sequence=sequence_box[0],
                    )
                    db.add(sub_step)
                    sequence_box[0] += 1
                    tokens += event["tokens_used"]
                    await db.commit()  # per-substep commit so SSE pollers on another connection see live progress
                    if event["agent_role"] == "reviewer":
                        reviewer_step_id = sub_step.id
                        review_payload = event["output"]
            finally:
                current_workspace_id.reset(ctx_token)

            if reviewer_step_id and review_payload:
                expected = set((final_state.get("reasoning") or {}).get("candidate_tools", []))
                actual = {r["name"] for r in final_state.get("tool_results", [])}
                tool_accuracy = round(len(expected & actual) / len(expected), 3) if expected else 1.0
                db.add(
                    Evaluation(
                        execution_step_id=reviewer_step_id,
                        groundedness=review_payload["groundedness"],
                        relevance=review_payload["relevance"],
                        faithfulness=review_payload["faithfulness"],
                        tool_accuracy=tool_accuracy,
                        confidence=review_payload["confidence"],
                        latency_ms=int((time.perf_counter() - start) * 1000),
                        estimated_cost_usd=round(tokens * _TOKEN_COST_PER_TOKEN, 6),
                        model=llm.model if not llm.mock else "mock-flowmind-1",
                    )
                )
                await db.commit()

            output = {
                "final_response": final_state.get("final_response"),
                "classification": final_state.get("classification"),
                "reasoning": final_state.get("reasoning"),
                "review": final_state.get("review"),
                "tool_results": final_state.get("tool_results"),
            }

        elif node.type == NodeType.TOOL:
            tool_key = node.config.get("tool_key")
            definition = get_tool(tool_key)
            if definition is None:
                raise ValueError(f"Unknown tool_key '{tool_key}'")
            args = render(node.config.get("arguments", {}), context)
            outcome = await definition.call(args, tool_ctx)
            output = outcome["result"]
            tokens = 0
            if tool_key in _TOOL_EVENT_MAP:
                await emit_event(
                    db,
                    workspace_id=execution.workspace_id,
                    type=_TOOL_EVENT_MAP[tool_key],
                    source=f"workflow:{node.workflow_id}",
                    payload={"node_key": node.node_key, "tool": tool_key, "result": output},
                )

        elif node.type == NodeType.EMAIL:
            definition = get_tool("send_email")
            args = render(node.config.get("arguments", {}), context)
            outcome = await definition.call(args, tool_ctx)
            output = outcome["result"]
            tokens = 0
            await emit_event(
                db,
                workspace_id=execution.workspace_id,
                type=EventType.EMAIL_SENT,
                source=f"workflow:{node.workflow_id}",
                payload={"node_key": node.node_key, "to": args.get("to")},
            )

        elif node.type == NodeType.SLACK:
            message = render(node.config.get("message", "Workflow notification"), context)
            definition = get_tool("send_slack_message")
            outcome = await definition.call({"text": message, "channel": node.config.get("channel")}, tool_ctx)
            output = {**outcome["result"], "channel": node.config.get("channel", "#general"), "message": message}
            tokens = 0

        elif node.type == NodeType.DATABASE:
            output = {
                "query": node.config.get("query", ""),
                "rows": [{"id": 1, "note": "mock row — connect a real DB integration to replace this"}],
                "row_count": 1,
            }
            tokens = 0

        elif node.type == NodeType.CONDITION:
            result = evaluate_condition(node.config.get("condition", {}), context)
            context[f"branch:{node.node_key}"] = "true" if result else "false"
            output = {"result": result}
            tokens = 0

        elif node.type == NodeType.LOOP:
            items = resolve_path(node.config.get("items_path", ""), context)
            items = items if isinstance(items, list) else []
            if items:
                context["loop_item"] = items[0]
            output = {"iterations": len(items), "note": "Loop body runs once against the first item in this build."}
            tokens = 0

        elif node.type == NodeType.DELAY:
            seconds = min(float(node.config.get("seconds", 1)), 5.0)
            await asyncio.sleep(seconds)
            output = {"waited_seconds": seconds}
            tokens = 0

        elif node.type == NodeType.HUMAN_APPROVAL:
            output = {"approved": True}
            tokens = 0

        elif node.type == NodeType.OUTPUT:
            output = {k: v for k, v in context.items() if not k.startswith("branch:")}
            tokens = 0

        else:
            output = {}
            tokens = 0

        latency_ms = int((time.perf_counter() - start) * 1000)
        return output, tokens, StepStatus.SUCCEEDED, None, latency_ms

    except Exception as exc:  # noqa: BLE001 — surfaced as a failed step, not a crash
        latency_ms = int((time.perf_counter() - start) * 1000)
        return {}, 0, StepStatus.FAILED, str(exc), latency_ms


async def run_workflow(db: AsyncSession, workflow: Workflow, execution: WorkflowExecution) -> None:
    run_start = time.perf_counter()
    tool_ctx = await load_tool_context(db, execution.workspace_id)
    node_keys = [n.node_key for n in workflow.nodes]
    nodes_by_key = {n.node_key: n for n in workflow.nodes}
    order = _topo_order(node_keys, workflow.edges)

    context: dict[str, Any] = {
        "input": {
            "text": execution.input_payload.get("input_text", ""),
            "payload": execution.input_payload,
        }
    }
    saved = execution.output_payload or {}
    approved: set[str] = set(saved.get("_approved", []))
    skip_targets: set[str] = set(saved.get("_skipped", []))
    done_keys = {s.node_key for s in execution.steps if s.status == StepStatus.SUCCEEDED and s.step_type == "node"}
    # Replay outputs of already-completed nodes into context so a resumed run
    # can still template off them — including the branch:<node_key> marker a
    # CONDITION node leaves behind, which downstream _edge_blocked() checks
    # gate on. Without this, a run that pauses at a HUMAN_APPROVAL node after
    # a condition and resumes later starts from a blank context, the branch
    # marker never gets recreated, and _edge_blocked() treats every branch as
    # unblocked — both the true and false paths would run.
    for step in execution.steps:
        if step.node_key and step.status == StepStatus.SUCCEEDED and step.step_type == "node":
            context[step.node_key] = step.output_data or {}
            step_node = nodes_by_key.get(step.node_key)
            if step_node is not None and step_node.type == NodeType.CONDITION:
                result = (step.output_data or {}).get("result")
                context[f"branch:{step.node_key}"] = "true" if result else "false"

    sequence_box = [len(execution.steps)]
    execution.status = ExecutionStatus.RUNNING
    if execution.started_at is None:
        execution.started_at = datetime.now(timezone.utc).isoformat()

    for node_key in order:
        if node_key in done_keys or node_key in skip_targets:
            continue
        node = nodes_by_key[node_key]
        incomers = [e for e in workflow.edges if e.target_node_key == node_key]
        if incomers and all(_edge_blocked(e, context, skip_targets) for e in incomers):
            skip_targets.add(node_key)
            db.add(
                ExecutionStep(
                    execution_id=execution.id,
                    node_key=node_key,
                    step_type="node",
                    name=node.label,
                    status=StepStatus.SKIPPED,
                    sequence=sequence_box[0],
                )
            )
            sequence_box[0] += 1
            await db.commit()
            continue

        if node.type == NodeType.HUMAN_APPROVAL and node_key not in approved:
            execution.status = ExecutionStatus.WAITING_APPROVAL
            execution.latency_ms = (execution.latency_ms or 0) + int((time.perf_counter() - run_start) * 1000)
            execution.output_payload = {**saved, "_approved": list(approved), "_skipped": list(skip_targets)}
            db.add(
                ExecutionStep(
                    execution_id=execution.id,
                    node_key=node_key,
                    step_type="node",
                    name=node.label,
                    status=StepStatus.PENDING,
                    sequence=sequence_box[0],
                )
            )
            await emit_event(
                db,
                workspace_id=execution.workspace_id,
                type=EventType.APPROVAL_REQUESTED,
                source=f"workflow:{workflow.id}",
                payload={"execution_id": str(execution.id), "node_key": node_key},
            )
            await db.commit()
            return

        output, tokens, status, error, latency_ms = await _execute_node(db, execution, node, context, sequence_box, tool_ctx)
        db.add(
            ExecutionStep(
                execution_id=execution.id,
                node_key=node_key,
                step_type="node",
                name=node.label,
                status=status,
                input_data={"config": node.config},
                output_data=output,
                error=error,
                latency_ms=latency_ms,
                tokens_used=tokens,
                sequence=sequence_box[0],
            )
        )
        sequence_box[0] += 1
        context[node_key] = output
        execution.tokens_used += tokens

        if status == StepStatus.FAILED:
            execution.status = ExecutionStatus.FAILED
            execution.error = error
            execution.finished_at = datetime.now(timezone.utc).isoformat()
            execution.latency_ms = (execution.latency_ms or 0) + int((time.perf_counter() - run_start) * 1000)
            await db.commit()
            return

        if node.type == NodeType.OUTPUT:
            execution.output_payload = output
        await db.commit()

    execution.status = ExecutionStatus.SUCCEEDED
    execution.finished_at = datetime.now(timezone.utc).isoformat()
    execution.latency_ms = (execution.latency_ms or 0) + int((time.perf_counter() - run_start) * 1000)
    execution.cost_usd = round(execution.tokens_used * _TOKEN_COST_PER_TOKEN, 6)
    await emit_event(
        db,
        workspace_id=execution.workspace_id,
        type=EventType.WORKFLOW_EXECUTED,
        source=f"workflow:{workflow.id}",
        payload={"execution_id": str(execution.id), "status": "succeeded", "tokens_used": execution.tokens_used},
        entity_type="workflow_execution",
        entity_id=execution.id,
    )
    await db.commit()


async def approve_step(db: AsyncSession, execution: WorkflowExecution, node_key: str) -> None:
    saved = execution.output_payload or {}
    approved = set(saved.get("_approved", []))
    approved.add(node_key)
    execution.output_payload = {**saved, "_approved": list(approved)}
    await emit_event(
        db,
        workspace_id=execution.workspace_id,
        type=EventType.APPROVAL_GRANTED,
        source="human",
        payload={"execution_id": str(execution.id), "node_key": node_key},
    )
    await db.commit()

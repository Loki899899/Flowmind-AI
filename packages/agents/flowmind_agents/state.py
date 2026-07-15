"""LangGraph state schema shared by every node in the pipeline."""
from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class TraceEvent(TypedDict):
    agent_role: str
    name: str
    status: str  # succeeded | failed
    input: dict[str, Any]
    output: dict[str, Any]
    latency_ms: int
    tokens_used: int
    sequence: int


class AgentState(TypedDict, total=False):
    workspace_id: str
    conversation_id: str | None
    trigger_source: str
    input_text: str
    input_payload: dict[str, Any]
    available_tool_keys: list[str]

    plan: dict[str, Any] | None
    retrieved_chunks: list[dict[str, Any]]
    classification: dict[str, Any] | None
    reasoning: dict[str, Any] | None
    tool_calls: Annotated[list[dict[str, Any]], operator.add]
    tool_results: Annotated[list[dict[str, Any]], operator.add]
    review: dict[str, Any] | None
    final_response: dict[str, Any] | None
    memory_summary: str | None

    retry_count: int
    max_retries: int
    trace: Annotated[list[TraceEvent], operator.add]
    total_tokens: Annotated[int, operator.add]

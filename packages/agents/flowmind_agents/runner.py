"""High-level entry point: run the agent graph and stream step-by-step trace
events as they complete, so a caller (e.g. the FastAPI execution engine) can
persist ExecutionStep rows and push SSE updates in real time."""
from __future__ import annotations

from collections.abc import AsyncIterator

from flowmind_agents.graph import build_graph, initial_state
from flowmind_agents.llm import LLMClient
from flowmind_agents.nodes.retriever import RetrieverFn
from flowmind_agents.state import AgentState, TraceEvent


def _build(
    *,
    workspace_id: str,
    input_text: str,
    input_payload: dict | None,
    trigger_source: str,
    conversation_id: str | None,
    available_tool_keys: list[str] | None,
    llm: LLMClient | None,
    retriever_fn: RetrieverFn | None,
    max_retries: int,
):
    compiled = build_graph(llm=llm, retriever_fn=retriever_fn)
    state = initial_state(
        workspace_id=workspace_id,
        input_text=input_text,
        input_payload=input_payload,
        trigger_source=trigger_source,
        conversation_id=conversation_id,
        available_tool_keys=available_tool_keys,
        max_retries=max_retries,
    )
    return compiled, state


async def stream_run(
    *,
    workspace_id: str,
    input_text: str,
    input_payload: dict | None = None,
    trigger_source: str = "manual",
    conversation_id: str | None = None,
    available_tool_keys: list[str] | None = None,
    llm: LLMClient | None = None,
    retriever_fn: RetrieverFn | None = None,
    max_retries: int = 2,
) -> AsyncIterator[TraceEvent | dict]:
    """Yields TraceEvent dicts as each node completes (single graph execution),
    then a final dict `{"__final__": AgentState}` with the terminal snapshot."""
    compiled, state = _build(
        workspace_id=workspace_id,
        input_text=input_text,
        input_payload=input_payload,
        trigger_source=trigger_source,
        conversation_id=conversation_id,
        available_tool_keys=available_tool_keys,
        llm=llm,
        retriever_fn=retriever_fn,
        max_retries=max_retries,
    )

    seen = 0
    snapshot: AgentState = state
    async for snapshot in compiled.astream(state, stream_mode="values"):
        trace = snapshot.get("trace", [])
        for event in trace[seen:]:
            yield event
        seen = len(trace)
    yield {"__final__": snapshot}


async def run(
    *,
    workspace_id: str,
    input_text: str,
    input_payload: dict | None = None,
    trigger_source: str = "manual",
    conversation_id: str | None = None,
    available_tool_keys: list[str] | None = None,
    llm: LLMClient | None = None,
    retriever_fn: RetrieverFn | None = None,
    max_retries: int = 2,
) -> AgentState:
    compiled, state = _build(
        workspace_id=workspace_id,
        input_text=input_text,
        input_payload=input_payload,
        trigger_source=trigger_source,
        conversation_id=conversation_id,
        available_tool_keys=available_tool_keys,
        llm=llm,
        retriever_fn=retriever_fn,
        max_retries=max_retries,
    )
    return await compiled.ainvoke(state)

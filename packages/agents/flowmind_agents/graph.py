"""Builds the LangGraph StateGraph wiring the 7 agents into the pipeline:

Planner -> Retriever -> Reasoning -> Tool Executor -> Reviewer
   -> (approved) -> Response Generator -> Memory -> END
   -> (rejected, retries left) -> back to Reasoning
"""
from __future__ import annotations

from functools import partial

from langgraph.graph import END, StateGraph

from flowmind_agents.llm import LLMClient
from flowmind_agents.nodes import memory, planner, reasoning, response_generator, reviewer, tool_executor
from flowmind_agents.nodes import retriever as retriever_node
from flowmind_agents.nodes.retriever import RetrieverFn
from flowmind_agents.state import AgentState


def build_graph(*, llm: LLMClient | None = None, retriever_fn: RetrieverFn | None = None):
    llm = llm or LLMClient()
    graph = StateGraph(AgentState)

    graph.add_node("planner", partial(planner.run, llm=llm))
    graph.add_node("retriever", partial(retriever_node.run, retriever_fn=retriever_fn))
    graph.add_node("reasoning", partial(reasoning.run, llm=llm))
    graph.add_node("tool_executor", partial(tool_executor.run, llm=llm))
    graph.add_node("reviewer", partial(reviewer.run, llm=llm))
    graph.add_node("response_generator", partial(response_generator.run, llm=llm))
    graph.add_node("memory", memory.run)

    graph.set_entry_point("planner")
    graph.add_edge("planner", "retriever")
    graph.add_edge("retriever", "reasoning")
    graph.add_edge("reasoning", "tool_executor")
    graph.add_edge("tool_executor", "reviewer")
    graph.add_conditional_edges(
        "reviewer",
        reviewer.should_retry,
        {"reasoning": "reasoning", "response_generator": "response_generator"},
    )
    graph.add_edge("response_generator", "memory")
    graph.add_edge("memory", END)

    return graph.compile()


def initial_state(
    *,
    workspace_id: str,
    input_text: str,
    input_payload: dict | None = None,
    trigger_source: str = "manual",
    conversation_id: str | None = None,
    available_tool_keys: list[str] | None = None,
    max_retries: int = 2,
) -> AgentState:
    return AgentState(
        workspace_id=workspace_id,
        conversation_id=conversation_id,
        trigger_source=trigger_source,
        input_text=input_text,
        input_payload=input_payload or {},
        available_tool_keys=available_tool_keys
        or [
            "search_user",
            "create_ticket",
            "update_crm",
            "schedule_meeting",
            "send_email",
            "search_documentation",
            "create_invoice",
            "generate_report",
        ],
        plan=None,
        retrieved_chunks=[],
        classification=None,
        reasoning=None,
        tool_calls=[],
        tool_results=[],
        review=None,
        final_response=None,
        memory_summary=None,
        retry_count=0,
        max_retries=max_retries,
        trace=[],
        total_tokens=0,
    )

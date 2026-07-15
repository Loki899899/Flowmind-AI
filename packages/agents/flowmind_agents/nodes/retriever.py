import time
from collections.abc import Awaitable, Callable

from flowmind_agents.nodes._helpers import trace_event
from flowmind_agents.state import AgentState

RetrieverFn = Callable[[str, str, int], Awaitable[list[dict]]]


async def _fallback_retriever(query: str, workspace_id: str, top_k: int) -> list[dict]:
    return [
        {
            "document_title": "Onboarding Guide",
            "chunk_text": "New workspaces should connect at least one CRM and one ticketing integration before activating workflows.",
            "similarity": 0.61,
        }
    ]


async def run(state: AgentState, retriever_fn: RetrieverFn | None = None) -> dict:
    sequence = len(state.get("trace", []))
    fn = retriever_fn or _fallback_retriever
    start = time.perf_counter()
    chunks = await fn(state["input_text"], state.get("workspace_id", ""), 3)
    latency_ms = int((time.perf_counter() - start) * 1000)
    return {
        "retrieved_chunks": chunks,
        "trace": [
            trace_event(
                agent_role="retriever",
                name="Retriever Agent",
                status="succeeded",
                input_data={"query": state["input_text"], "top_k": 3},
                output_data={"chunks": chunks},
                latency_ms=latency_ms,
                tokens_used=0,
                sequence=sequence,
            )
        ],
    }

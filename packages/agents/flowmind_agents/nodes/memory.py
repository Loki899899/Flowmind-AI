from flowmind_agents.nodes._helpers import trace_event
from flowmind_agents.state import AgentState


async def run(state: AgentState) -> dict:
    sequence = len(state.get("trace", []))
    final = state.get("final_response") or {}
    summary = final.get("summary") or "Interaction completed."
    return {
        "memory_summary": summary,
        "trace": [
            trace_event(
                agent_role="memory",
                name="Memory Agent",
                status="succeeded",
                input_data={"final_response": final},
                output_data={"memory_summary": summary},
                latency_ms=1,
                tokens_used=0,
                sequence=sequence,
            )
        ],
    }

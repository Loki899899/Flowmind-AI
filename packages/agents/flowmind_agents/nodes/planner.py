from flowmind_agents.llm import LLMClient
from flowmind_agents.nodes._helpers import trace_event
from flowmind_agents.prompts import PLANNER_PROMPT
from flowmind_agents.schemas import PlanOutput
from flowmind_agents.state import AgentState


async def run(state: AgentState, llm: LLMClient) -> dict:
    sequence = len(state.get("trace", []))
    messages = [
        {"role": "system", "content": PLANNER_PROMPT},
        {"role": "user", "content": state["input_text"]},
    ]
    response = await llm.chat(messages, response_schema=PlanOutput)
    plan = response.structured or {}
    return {
        "plan": plan,
        "total_tokens": response.input_tokens + response.output_tokens,
        "trace": [
            trace_event(
                agent_role="planner",
                name="Planner Agent",
                status="succeeded",
                input_data={"input_text": state["input_text"]},
                output_data=plan,
                latency_ms=response.latency_ms,
                tokens_used=response.input_tokens + response.output_tokens,
                sequence=sequence,
            )
        ],
    }

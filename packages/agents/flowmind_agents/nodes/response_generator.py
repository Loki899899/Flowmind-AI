import json

from flowmind_agents.llm import LLMClient
from flowmind_agents.nodes._helpers import trace_event
from flowmind_agents.prompts import RESPONSE_GENERATOR_PROMPT
from flowmind_agents.schemas import ResponseOutput
from flowmind_agents.state import AgentState


async def run(state: AgentState, llm: LLMClient) -> dict:
    sequence = len(state.get("trace", []))
    messages = [
        {"role": "system", "content": RESPONSE_GENERATOR_PROMPT},
        {
            "role": "user",
            "content": (
                f"Original request: {state['input_text']}\n"
                f"Reasoning: {json.dumps(state.get('reasoning') or {})}\n"
                f"Tool results: {json.dumps(state.get('tool_results') or [])}\n"
                f"Review feedback: {json.dumps(state.get('review') or {})}"
            ),
        },
    ]
    response = await llm.chat(messages, response_schema=ResponseOutput)
    final = response.structured or {"message": response.content, "channel": "email", "summary": response.content[:120]}
    return {
        "final_response": final,
        "total_tokens": response.input_tokens + response.output_tokens,
        "trace": [
            trace_event(
                agent_role="response_generator",
                name="Response Generator Agent",
                status="succeeded",
                input_data={"review": state.get("review")},
                output_data=final,
                latency_ms=response.latency_ms,
                tokens_used=response.input_tokens + response.output_tokens,
                sequence=sequence,
            )
        ],
    }

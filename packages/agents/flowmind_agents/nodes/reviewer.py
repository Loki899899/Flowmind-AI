import json

from flowmind_agents.llm import LLMClient
from flowmind_agents.nodes._helpers import trace_event
from flowmind_agents.prompts import REVIEWER_PROMPT
from flowmind_agents.schemas import ReviewOutput
from flowmind_agents.state import AgentState


async def run(state: AgentState, llm: LLMClient) -> dict:
    sequence = len(state.get("trace", []))
    messages = [
        {"role": "system", "content": REVIEWER_PROMPT},
        {
            "role": "user",
            "content": (
                f"Proposed action: {json.dumps(state.get('reasoning') or {})}\n"
                f"Tool results: {json.dumps(state.get('tool_results') or [])}\n"
                f"Retrieved context count: {len(state.get('retrieved_chunks') or [])}"
            ),
        },
    ]
    response = await llm.chat(messages, response_schema=ReviewOutput)
    review = response.structured or {"approved": True, "feedback": "", "groundedness": 0.8, "relevance": 0.8, "faithfulness": 0.8, "confidence": 0.8}
    return {
        "review": review,
        "retry_count": state.get("retry_count", 0) + (0 if review.get("approved") else 1),
        "total_tokens": response.input_tokens + response.output_tokens,
        "trace": [
            trace_event(
                agent_role="reviewer",
                name="Reviewer Agent",
                status="succeeded" if review.get("approved") else "failed",
                input_data={"reasoning": state.get("reasoning"), "tool_results": state.get("tool_results")},
                output_data=review,
                latency_ms=response.latency_ms,
                tokens_used=response.input_tokens + response.output_tokens,
                sequence=sequence,
            )
        ],
    }


def should_retry(state: AgentState) -> str:
    review = state.get("review") or {}
    if review.get("approved", True):
        return "response_generator"
    if state.get("retry_count", 0) >= state.get("max_retries", 2):
        return "response_generator"
    return "reasoning"

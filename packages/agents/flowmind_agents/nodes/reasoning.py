import json

from flowmind_agents.llm import LLMClient
from flowmind_agents.nodes._helpers import trace_event
from flowmind_agents.prompts import CLASSIFICATION_PROMPT, REASONING_PROMPT
from flowmind_agents.schemas import ClassificationOutput, ReasoningOutput
from flowmind_agents.state import AgentState


async def run(state: AgentState, llm: LLMClient) -> dict:
    """Runs the classification sub-step then the reasoning step — both are
    part of the Reasoning Agent's responsibility, but tracked as two trace
    events so the execution viewer shows them distinctly."""
    trace: list = []
    total_tokens = 0
    sequence = len(state.get("trace", []))

    classify_messages = [
        {"role": "system", "content": CLASSIFICATION_PROMPT},
        {"role": "user", "content": state["input_text"]},
    ]
    classify_response = await llm.chat(classify_messages, response_schema=ClassificationOutput)
    classification = classify_response.structured or {}
    total_tokens += classify_response.input_tokens + classify_response.output_tokens
    trace.append(
        trace_event(
            agent_role="reasoning",
            name="Classification",
            status="succeeded",
            input_data={"input_text": state["input_text"]},
            output_data=classification,
            latency_ms=classify_response.latency_ms,
            tokens_used=classify_response.input_tokens + classify_response.output_tokens,
            sequence=sequence,
        )
    )

    context_blob = "\n".join(
        f"- ({c['similarity']:.2f}) {c['document_title']}: {c['chunk_text']}"
        for c in state.get("retrieved_chunks", [])
    )
    reasoning_messages = [
        {"role": "system", "content": REASONING_PROMPT},
        {
            "role": "user",
            "content": (
                f"Request: {state['input_text']}\n\n"
                f"Classification: {json.dumps(classification)}\n\n"
                f"Retrieved context:\n{context_blob}"
            ),
        },
    ]
    reasoning_response = await llm.chat(reasoning_messages, response_schema=ReasoningOutput)
    reasoning = reasoning_response.structured or {}
    total_tokens += reasoning_response.input_tokens + reasoning_response.output_tokens
    trace.append(
        trace_event(
            agent_role="reasoning",
            name="Reasoning Agent",
            status="succeeded",
            input_data={"classification": classification, "context": context_blob},
            output_data=reasoning,
            latency_ms=reasoning_response.latency_ms,
            tokens_used=reasoning_response.input_tokens + reasoning_response.output_tokens,
            sequence=sequence + 1,
        )
    )

    return {
        "classification": classification,
        "reasoning": reasoning,
        "total_tokens": total_tokens,
        "trace": trace,
    }

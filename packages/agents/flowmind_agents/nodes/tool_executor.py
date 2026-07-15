from flowmind_agents.llm import LLMClient
from flowmind_agents.nodes._helpers import trace_event
from flowmind_agents.prompts import TOOL_EXECUTOR_PROMPT
from flowmind_agents.state import AgentState
from flowmind_tools import get_tool, openai_tool_specs


async def run(state: AgentState, llm: LLMClient) -> dict:
    sequence = len(state.get("trace", []))
    reasoning = state.get("reasoning") or {}
    candidates = reasoning.get("candidate_tools") or []
    available = state.get("available_tool_keys") or []
    usable = [t for t in candidates if t in available] or [t for t in available if t in candidates]
    if not usable and not reasoning.get("needs_tools", True):
        return {
            "trace": [
                trace_event(
                    agent_role="tool_executor",
                    name="Tool Executor Agent",
                    status="succeeded",
                    input_data={"candidate_tools": candidates},
                    output_data={"note": "No tool execution required"},
                    latency_ms=0,
                    tokens_used=0,
                    sequence=sequence,
                )
            ]
        }

    specs = openai_tool_specs(usable or available)
    decide_messages = [
        {"role": "system", "content": TOOL_EXECUTOR_PROMPT},
        {"role": "user", "content": f"Proposed action: {reasoning.get('proposed_action', '')}\nRequest: {state['input_text']}"},
    ]
    decision = await llm.chat(decide_messages, tools=specs)

    trace = [
        trace_event(
            agent_role="tool_executor",
            name="Tool Executor Agent — decision",
            status="succeeded",
            input_data={"candidate_tools": usable},
            output_data={"selected": [tc.name for tc in decision.tool_calls]},
            latency_ms=decision.latency_ms,
            tokens_used=decision.input_tokens + decision.output_tokens,
            sequence=sequence,
        )
    ]
    tool_calls: list[dict] = []
    tool_results: list[dict] = []
    total_tokens = decision.input_tokens + decision.output_tokens

    for i, call in enumerate(decision.tool_calls):
        definition = get_tool(call.name)
        if definition is None:
            continue
        outcome = await definition.call(call.arguments)
        tool_calls.append({"name": call.name, "arguments": call.arguments})
        tool_results.append({"name": call.name, "result": outcome["result"], "latency_ms": outcome["latency_ms"]})
        trace.append(
            trace_event(
                agent_role="tool_executor",
                name=f"Tool: {definition.name}",
                status="succeeded",
                input_data=call.arguments,
                output_data=outcome["result"],
                latency_ms=outcome["latency_ms"],
                tokens_used=0,
                sequence=sequence + 1 + i,
            )
        )

    return {
        "tool_calls": tool_calls,
        "tool_results": tool_results,
        "total_tokens": total_tokens,
        "trace": trace,
    }

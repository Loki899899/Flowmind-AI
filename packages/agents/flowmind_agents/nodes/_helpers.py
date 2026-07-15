import time
from contextlib import contextmanager
from typing import Any

from flowmind_agents.state import TraceEvent


@contextmanager
def timed():
    start = time.perf_counter()
    box: dict[str, int] = {}
    try:
        yield box
    finally:
        box["latency_ms"] = int((time.perf_counter() - start) * 1000)


def trace_event(
    *,
    agent_role: str,
    name: str,
    status: str,
    input_data: dict[str, Any],
    output_data: dict[str, Any],
    latency_ms: int,
    tokens_used: int,
    sequence: int,
) -> TraceEvent:
    return TraceEvent(
        agent_role=agent_role,
        name=name,
        status=status,
        input=input_data,
        output=output_data,
        latency_ms=latency_ms,
        tokens_used=tokens_used,
        sequence=sequence,
    )

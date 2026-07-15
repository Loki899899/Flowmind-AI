"""Tool registry: every tool an agent can call is registered here with a
JSON-schema signature (derived from a Pydantic model) plus an executor.

This mirrors how a real deployment would work — the schema is what gets sent
to the LLM for function-calling. Most executors are still mock/deterministic
(no real vendor to call for a generic "CRM" or "billing" provider), but a few
(send_email, send_slack_message, create_jira_ticket, create_zendesk_ticket)
place a real call when the workspace has that integration connected, falling
back to the same deterministic mock behavior when it doesn't — same pattern
as MOCK_LLM, so the product stays demoable with zero configuration.
"""
from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel


@dataclass(frozen=True)
class ToolContext:
    """Per-call context threaded into every executor: which workspace is
    running this tool, and that workspace's connected-integration configs
    (keyed by provider, e.g. "slack" -> {"webhook_url": "..."})."""

    workspace_id: uuid.UUID | None = None
    integrations: dict[str, dict[str, Any]] = field(default_factory=dict)

    @classmethod
    def empty(cls) -> "ToolContext":
        return cls()

    def config_for(self, provider: str) -> dict[str, Any] | None:
        return self.integrations.get(provider)


@dataclass(frozen=True)
class ToolDefinition:
    key: str
    name: str
    description: str
    category: str
    integration_provider: str | None
    params_model: type[BaseModel]
    returns_model: type[BaseModel]
    executor: Callable[[BaseModel, ToolContext], Awaitable[Any]]

    @property
    def parameters_schema(self) -> dict[str, Any]:
        return self.params_model.model_json_schema()

    @property
    def returns_schema(self) -> dict[str, Any]:
        return self.returns_model.model_json_schema()

    def as_openai_function(self) -> dict[str, Any]:
        """OpenAI/Gemini-compatible function-calling tool spec."""
        return {
            "type": "function",
            "function": {
                "name": self.key,
                "description": self.description,
                "parameters": self.parameters_schema,
            },
        }

    async def call(self, arguments: dict[str, Any], ctx: ToolContext | None = None) -> dict[str, Any]:
        params = self.params_model.model_validate(arguments)
        start = time.perf_counter()
        result = await self.executor(params, ctx or ToolContext.empty())
        latency_ms = int((time.perf_counter() - start) * 1000)
        payload = result.model_dump() if isinstance(result, BaseModel) else result
        return {"result": payload, "latency_ms": latency_ms}


_REGISTRY: dict[str, ToolDefinition] = {}


def register_tool(definition: ToolDefinition) -> ToolDefinition:
    _REGISTRY[definition.key] = definition
    return definition


def get_tool(key: str) -> ToolDefinition | None:
    return _REGISTRY.get(key)


def list_tools() -> list[ToolDefinition]:
    return list(_REGISTRY.values())


def openai_tool_specs(keys: list[str] | None = None) -> list[dict[str, Any]]:
    tools = list_tools() if keys is None else [t for t in list_tools() if t.key in keys]
    return [t.as_openai_function() for t in tools]

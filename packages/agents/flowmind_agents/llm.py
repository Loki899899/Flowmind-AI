"""Thin, provider-agnostic LLM client.

Talks to any OpenAI-compatible chat-completions endpoint (OpenAI itself, or
Gemini via its OpenAI-compatibility layer). When no API key is configured —
or MOCK_LLM=true — falls back to a deterministic mock engine so the entire
product is demoable offline with zero cost and zero external dependency.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel


def _env_bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).lower() in ("1", "true", "yes")


@dataclass
class ToolCallRequest:
    name: str
    arguments: dict[str, Any]
    call_id: str = ""


@dataclass
class LLMResponse:
    content: str
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    structured: dict[str, Any] | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = "mock"
    latency_ms: int = 0


class LLMClient:
    """Provider-agnostic chat client with an offline mock fallback."""

    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        mock: bool | None = None,
    ) -> None:
        self.provider = provider or os.environ.get("LLM_PROVIDER", "openai")
        self.model = model or os.environ.get("OPENAI_CHAT_MODEL", "gpt-4o-mini")
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.mock = mock if mock is not None else (_env_bool("MOCK_LLM", True) or not self.api_key or self.api_key.startswith("sk-your"))
        self._client = None
        if not self.mock:
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        tools: list[dict[str, Any]] | None = None,
        response_schema: type[BaseModel] | None = None,
        temperature: float = 0.2,
    ) -> LLMResponse:
        start = time.perf_counter()
        if self.mock:
            response = _mock_chat(messages, tools=tools, response_schema=response_schema)
        else:
            response = await self._live_chat(
                messages, tools=tools, response_schema=response_schema, temperature=temperature
            )
        response.latency_ms = int((time.perf_counter() - start) * 1000)
        return response

    async def _live_chat(
        self,
        messages: list[dict[str, str]],
        *,
        tools: list[dict[str, Any]] | None,
        response_schema: type[BaseModel] | None,
        temperature: float,
    ) -> LLMResponse:
        kwargs: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": temperature}
        if tools:
            kwargs["tools"] = tools
        if response_schema is not None:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_schema.__name__,
                    "schema": response_schema.model_json_schema(),
                },
            }
        completion = await self._client.chat.completions.create(**kwargs)
        choice = completion.choices[0]
        content = choice.message.content or ""
        tool_calls = [
            ToolCallRequest(name=tc.function.name, arguments=json.loads(tc.function.arguments), call_id=tc.id)
            for tc in (choice.message.tool_calls or [])
        ]
        structured = json.loads(content) if response_schema is not None and content else None
        usage = completion.usage
        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            structured=structured,
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
            model=self.model,
        )


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _mock_chat(
    messages: list[dict[str, str]],
    *,
    tools: list[dict[str, Any]] | None,
    response_schema: type[BaseModel] | None,
) -> LLMResponse:
    """Deterministic offline mock. Inspects the system prompt to figure out
    which agent is calling (planner/classifier/reasoner/...) and returns a
    plausible, schema-valid response so the whole pipeline runs end to end
    without any API key."""
    from flowmind_agents.mock_engine import generate_mock_response

    system = next((m["content"] for m in messages if m["role"] == "system"), "")
    user = "\n".join(m["content"] for m in messages if m["role"] == "user")
    full_input = "\n".join(m["content"] for m in messages)

    content, tool_calls, structured = generate_mock_response(
        system=system, user=user, tools=tools, response_schema=response_schema
    )
    return LLMResponse(
        content=content,
        tool_calls=[ToolCallRequest(name=t["name"], arguments=t["arguments"], call_id=f"call_{i}") for i, t in enumerate(tool_calls)],
        structured=structured,
        input_tokens=_estimate_tokens(full_input),
        output_tokens=_estimate_tokens(content),
        model="mock-flowmind-1",
    )

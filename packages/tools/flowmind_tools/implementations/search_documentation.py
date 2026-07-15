"""Search Documentation tool.

Delegates to the RAG semantic search implementation when the host app wires
one in via `set_search_backend` (see apps/api startup); otherwise falls back
to a small canned corpus so the tool works standalone/offline.
"""
from collections.abc import Awaitable, Callable

from pydantic import BaseModel, Field

from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool


class SearchDocumentationParams(BaseModel):
    query: str = Field(..., description="Natural-language question or keywords")
    top_k: int = Field(3, ge=1, le=10)


class DocChunk(BaseModel):
    document_title: str
    chunk_text: str
    similarity: float


class SearchDocumentationResult(BaseModel):
    chunks: list[DocChunk]


_SEARCH_BACKEND: Callable[[str, int], Awaitable[list[DocChunk]]] | None = None

_FALLBACK_CORPUS = [
    ("Refund Policy", "Refunds are issued within 5-7 business days to the original payment method for cancellations made within 30 days of purchase."),
    ("SLA Overview", "Enterprise plans carry a 99.9% uptime SLA with 1-hour response time for Sev-1 incidents."),
    ("Onboarding Guide", "New workspaces should connect at least one CRM and one ticketing integration before activating workflows."),
]


def set_search_backend(fn: Callable[[str, int], Awaitable[list[DocChunk]]]) -> None:
    global _SEARCH_BACKEND
    _SEARCH_BACKEND = fn


async def execute(params: SearchDocumentationParams, ctx: ToolContext) -> SearchDocumentationResult:
    if _SEARCH_BACKEND is not None:
        chunks = await _SEARCH_BACKEND(params.query, params.top_k)
        return SearchDocumentationResult(chunks=chunks)

    scored = [
        DocChunk(
            document_title=title,
            chunk_text=text,
            similarity=round(0.55 + 0.1 * (i == 0), 3),
        )
        for i, (title, text) in enumerate(_FALLBACK_CORPUS[: params.top_k])
    ]
    return SearchDocumentationResult(chunks=scored)


TOOL = register_tool(
    ToolDefinition(
        key="search_documentation",
        name="Search Documentation",
        description="Semantic search over the internal knowledge base for policy, SLA, and how-to documentation.",
        category="knowledge",
        integration_provider=None,
        params_model=SearchDocumentationParams,
        returns_model=SearchDocumentationResult,
        executor=execute,
    )
)

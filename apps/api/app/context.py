"""Request-scoped context propagated into the agent graph.

The `search_documentation` tool is a globally registered callable (it lives
in the provider-agnostic `flowmind_tools` package and can't take a
workspace_id parameter the LLM would have to supply) — so the workflow
engine stashes the active workspace here before running an LLM node, and the
tool's search backend (wired in main.py) reads it back out."""
from contextvars import ContextVar

current_workspace_id: ContextVar[str | None] = ContextVar("current_workspace_id", default=None)

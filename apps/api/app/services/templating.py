"""Tiny `{{dotted.path}}` template renderer for workflow node configs — lets a
node's static config reference upstream node outputs from the shared run
context without pulling in a templating engine dependency."""
import re
from typing import Any

_TOKEN_RE = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")


def resolve_path(path: str, context: dict[str, Any]) -> Any:
    current: Any = context
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def render(value: Any, context: dict[str, Any]) -> Any:
    if isinstance(value, str):
        match = _TOKEN_RE.fullmatch(value.strip())
        if match:
            resolved = resolve_path(match.group(1), context)
            return resolved if resolved is not None else value

        def _sub(m: re.Match) -> str:
            resolved = resolve_path(m.group(1), context)
            return str(resolved) if resolved is not None else m.group(0)

        return _TOKEN_RE.sub(_sub, value)
    if isinstance(value, dict):
        return {k: render(v, context) for k, v in value.items()}
    if isinstance(value, list):
        return [render(v, context) for v in value]
    return value

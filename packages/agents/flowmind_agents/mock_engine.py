"""Deterministic offline stand-in for a real LLM.

Not a toy echo — it inspects the calling agent's system prompt + schema to
produce structurally valid, semantically plausible output for every node in
the graph, including picking real tools with real arguments. This is what
lets the whole product run and be demoed with MOCK_LLM=true and zero API keys.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

from flowmind_agents.schemas import (
    ClassificationOutput,
    PlanOutput,
    ReasoningOutput,
    ResponseOutput,
    ReviewOutput,
)

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def _extract_email(text: str) -> str:
    match = _EMAIL_RE.search(text)
    return match.group(0) if match else "customer@example.com"


def _first_line(text: str, limit: int = 120) -> str:
    line = next((ln.strip() for ln in text.strip().splitlines() if ln.strip()), "Customer request")
    return line[:limit]


_REQUEST_LABEL_RE = re.compile(r"(?:Original request|Request)\s*:\s*(.+)")


def _extract_request(text: str, limit: int = 120) -> str:
    """Pulls the underlying customer request out of a composed multi-section
    prompt (e.g. "Proposed action: ...\\nRequest: ...") instead of naively
    grabbing the first line, which would surface internal labels to users."""
    match = _REQUEST_LABEL_RE.search(text)
    if match:
        return match.group(1).strip()[:limit]
    return _first_line(text, limit)


_CATEGORY_ACTIONS = {
    "billing": "Issue a billing adjustment and notify the customer by email.",
    "bug": "File a support ticket for engineering and notify the customer by email.",
    "feature_request": "Log the request in the ticketing system for product review.",
    "complaint": "Create a high-priority support ticket, escalate the account in CRM, and send an empathetic email response.",
    "general": "Send a direct email response addressing the request.",
}

_CATEGORY_TOOLS = {
    "billing": ["create_invoice", "send_email"],
    "bug": ["create_ticket", "send_email"],
    "feature_request": ["create_ticket"],
    "complaint": ["create_ticket", "update_crm", "send_email"],
    "general": ["send_email"],
}


def _priority(text: str) -> str:
    lowered = text.lower()
    if any(w in lowered for w in ("urgent", "asap", "immediately", "critical")):
        return "urgent"
    if any(w in lowered for w in ("important", "high priority", "escalate")):
        return "high"
    if any(w in lowered for w in ("whenever", "no rush", "low priority")):
        return "low"
    return "medium"


def _sentiment(text: str) -> str:
    lowered = text.lower()
    if any(w in lowered for w in ("angry", "terrible", "worst", "unacceptable", "furious", "disappointed")):
        return "negative"
    if any(w in lowered for w in ("great", "thanks", "love", "awesome", "appreciate")):
        return "positive"
    return "neutral"


def _category(text: str) -> str:
    lowered = text.lower()
    if any(w in lowered for w in ("refund", "bill", "charge", "invoice", "payment")):
        return "billing"
    if any(w in lowered for w in ("bug", "error", "crash", "not working", "broken")):
        return "bug"
    if any(w in lowered for w in ("feature", "would like", "request", "wish")):
        return "feature_request"
    if any(w in lowered for w in ("complain", "unhappy", "angry", "disappointed", "issue")):
        return "complaint"
    return "general"


def _stable_float(seed: str, low: float, high: float) -> float:
    digest = int(hashlib.sha256(seed.encode()).hexdigest(), 16)
    return round(low + (digest % 1000) / 1000 * (high - low), 3)


_TOOL_KEYWORDS: dict[str, tuple[str, ...]] = {
    "create_ticket": ("ticket", "complaint", "issue", "bug", "broken", "not working"),
    "search_user": ("find user", "look up", "customer record", "who is", "account for"),
    "update_crm": ("update crm", "update account", "crm record", "tag account"),
    "schedule_meeting": ("schedule", "meeting", "call", "book time"),
    "send_email": ("email", "reply", "respond", "notify customer"),
    "search_documentation": ("policy", "how to", "documentation", "sla", "guide"),
    "create_invoice": ("invoice", "bill", "charge", "refund"),
    "generate_report": ("report", "summary", "analytics", "usage"),
}


def _tool_args(tool_name: str, user_text: str) -> dict[str, Any]:
    email = _extract_email(user_text)
    subject = _extract_request(user_text)
    if tool_name == "create_ticket":
        return {
            "subject": subject,
            "description": user_text.strip()[:1000] or subject,
            "priority": _priority(user_text),
            "customer_email": email,
            "category": _category(user_text),
        }
    if tool_name == "search_user":
        return {"query": email}
    if tool_name == "update_crm":
        return {
            "user_id": "usr_" + hashlib.sha256(email.encode()).hexdigest()[:8],
            "fields": {"status": "escalated", "last_contact_reason": _category(user_text)},
            "note": subject,
        }
    if tool_name == "schedule_meeting":
        return {"title": f"Follow-up: {subject}", "attendee_emails": [email], "duration_minutes": 30}
    if tool_name == "send_email":
        return {
            "to": email,
            "subject": f"Re: {subject}",
            "body": (
                f"Hi,\n\nThanks for reaching out. We've logged your request "
                f"(\"{subject}\") and our team is on it.\n\nBest,\nFlowMind Support"
            ),
        }
    if tool_name == "search_documentation":
        return {"query": subject, "top_k": 3}
    if tool_name == "create_invoice":
        return {
            "customer_email": email,
            "line_items": [{"description": "Service adjustment", "quantity": 1, "unit_price_usd": 49.0}],
        }
    if tool_name == "generate_report":
        return {"report_type": "workflow_summary", "period_days": 7}
    return {}


def _select_tools(available: list[str], user_text: str, limit: int = 2) -> list[str]:
    lowered = user_text.lower()
    scored = [
        name for name in available if any(kw in lowered for kw in _TOOL_KEYWORDS.get(name, ()))
    ]
    if not scored and available:
        scored = [available[0]]
    return scored[:limit]


def generate_mock_response(
    *,
    system: str,
    user: str,
    tools: list[dict[str, Any]] | None,
    response_schema: type | None,
) -> tuple[str, list[dict[str, Any]], dict[str, Any] | None]:
    schema_name = response_schema.__name__ if response_schema else None

    if schema_name == PlanOutput.__name__:
        category = _category(user)
        steps = [
            "Classify the incoming event",
            "Retrieve relevant knowledge base context",
            f"Reason about the {category.replace('_', ' ')} and decide on tool actions",
            "Execute the selected tools",
            "Review the proposed response for groundedness",
            "Generate the final customer-facing response",
            "Persist conversation memory",
        ]
        plan = PlanOutput(
            steps=steps,
            required_agents=["retriever", "reasoning", "tool_executor", "reviewer", "response_generator", "memory"],
            reasoning=f"Detected a '{category}' request with {_priority(user)} priority; routing through the full pipeline.",
        )
        return plan.reasoning, [], plan.model_dump()

    if schema_name == ReasoningOutput.__name__:
        # Derive off the request text alone, not the full prompt — the
        # retrieved-context section appended below it is generic policy
        # copy (e.g. "non-refundable") that would otherwise leak unrelated
        # keywords into classification.
        request_text = _extract_request(user)
        category = _category(request_text)
        out = ReasoningOutput(
            analysis=(
                f"This is a {_priority(request_text)}-priority {category.replace('_', ' ')} request "
                f"with {_sentiment(request_text)} sentiment."
            ),
            proposed_action=_CATEGORY_ACTIONS[category],
            needs_tools=True,
            candidate_tools=_CATEGORY_TOOLS[category],
        )
        return out.analysis, [], out.model_dump()

    if schema_name == ClassificationOutput.__name__:
        out = ClassificationOutput(
            category=_category(user),
            priority=_priority(user),
            sentiment=_sentiment(user),
            confidence=_stable_float(user, 0.78, 0.97),
        )
        return f"Classified as {out.category}/{out.priority}", [], out.model_dump()

    if schema_name == ReviewOutput.__name__:
        approved = "raise an error" not in user.lower()
        out = ReviewOutput(
            approved=approved,
            feedback="Response is grounded in retrieved context and matches tool outputs." if approved
            else "Proposed action lacks supporting evidence from retrieved documents; revise.",
            groundedness=_stable_float(user + "g", 0.8, 0.98) if approved else _stable_float(user + "g", 0.35, 0.55),
            relevance=_stable_float(user + "r", 0.82, 0.99),
            faithfulness=_stable_float(user + "f", 0.8, 0.97),
            confidence=_stable_float(user + "c", 0.75, 0.96),
        )
        return out.feedback, [], out.model_dump()

    if schema_name == ResponseOutput.__name__:
        subject = _extract_request(user)
        category = _category(subject)
        action = _CATEGORY_ACTIONS[category].rstrip(".").lower()
        message = (
            f"Hi there,\n\nThanks for contacting us about \"{subject}\". "
            f"We've reviewed the details and classified this as a {category.replace('_', ' ')} "
            f"with {_priority(subject)} priority. Our team has {action}, and we'll follow up shortly "
            f"with next steps.\n\nBest regards,\nFlowMind Support"
        )
        out = ResponseOutput(message=message, channel="email", summary=f"Handled {category} request: {subject}")
        return out.message, [], out.model_dump()

    if tools:
        available = [t["function"]["name"] for t in tools]
        chosen = _select_tools(available, user)
        tool_calls = [{"name": name, "arguments": _tool_args(name, user)} for name in chosen]
        content = f"Calling tools: {', '.join(chosen)}"
        return content, tool_calls, None

    return f"Acknowledged: {_first_line(user)}", [], None

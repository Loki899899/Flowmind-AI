"""Unit tests for the offline mock LLM engine — the thing that makes the
whole product demoable with MOCK_LLM=true and zero API keys. Several of
these lock in regressions found during manual verification (see git history
for the "billing request" mislabeling and the "Original request:" leaking
into customer-facing text)."""
import pytest

from flowmind_agents.mock_engine import (
    _category,
    _extract_email,
    _extract_request,
    _priority,
    _sentiment,
    generate_mock_response,
)
from flowmind_agents.schemas import (
    ClassificationOutput,
    PlanOutput,
    ReasoningOutput,
    ResponseOutput,
    ReviewOutput,
)


class TestCategory:
    def test_billing_keywords(self):
        assert _category("I want a refund for my last invoice") == "billing"

    def test_bug_keywords(self):
        assert _category("The app keeps crashing on login") == "bug"

    def test_feature_request_keywords(self):
        assert _category("I would like a dark mode feature") == "feature_request"

    def test_complaint_keywords(self):
        assert _category("I am so unhappy with this service") == "complaint"

    def test_general_fallback(self):
        assert _category("What time is your office open") == "general"


class TestPriority:
    @pytest.mark.parametrize("text", ["this is urgent", "please help asap", "this is critical"])
    def test_urgent(self, text):
        assert _priority(text) == "urgent"

    def test_high(self):
        assert _priority("please escalate this") == "high"

    def test_low(self):
        assert _priority("no rush, whenever works") == "low"

    def test_default_medium(self):
        assert _priority("just checking in") == "medium"


class TestSentiment:
    def test_negative(self):
        assert _sentiment("I am furious about this") == "negative"

    def test_positive(self):
        assert _sentiment("thanks so much, love this product") == "positive"

    def test_neutral_default(self):
        assert _sentiment("here is my question") == "neutral"


class TestExtractEmail:
    def test_finds_email(self):
        assert _extract_email("contact me at jane.doe@acme.com please") == "jane.doe@acme.com"

    def test_falls_back_when_absent(self):
        assert _extract_email("no email here") == "customer@example.com"


class TestExtractRequest:
    def test_pulls_labeled_request(self):
        text = "Proposed action: escalate\nRequest: my invoice was charged twice"
        assert _extract_request(text) == "my invoice was charged twice"

    def test_pulls_original_request_label(self):
        text = "Original request: help me reset my password\nReasoning: {}"
        assert _extract_request(text) == "help me reset my password"

    def test_falls_back_to_first_line(self):
        assert _extract_request("just a plain line of text") == "just a plain line of text"


class TestGenerateMockResponsePlan:
    def test_plan_output_shape(self):
        content, tool_calls, structured = generate_mock_response(
            system="planner prompt", user="my invoice was charged twice", tools=None, response_schema=PlanOutput
        )
        assert tool_calls == []
        assert structured is not None
        plan = PlanOutput.model_validate(structured)
        assert len(plan.steps) > 0
        assert "reasoning" in plan.required_agents or "retriever" in plan.required_agents


class TestGenerateMockResponseClassification:
    def test_billing_classification(self):
        _, _, structured = generate_mock_response(
            system="classify", user="I was charged twice for my subscription", tools=None,
            response_schema=ClassificationOutput,
        )
        out = ClassificationOutput.model_validate(structured)
        assert out.category == "billing"
        assert 0 <= out.confidence <= 1

    def test_confidence_is_deterministic(self):
        """Same input must produce the same mock score — no hidden randomness."""
        _, _, first = generate_mock_response(
            system="classify", user="my invoice was charged twice", tools=None, response_schema=ClassificationOutput
        )
        _, _, second = generate_mock_response(
            system="classify", user="my invoice was charged twice", tools=None, response_schema=ClassificationOutput
        )
        assert first == second


class TestGenerateMockResponseReasoning:
    def test_category_matches_classification_not_context_noise(self):
        """Regression: the reasoning prompt includes retrieved KB context
        (e.g. "non-refundable" policy text) appended after the request. The
        category must come from the request alone, not leak a "refund"
        match out of unrelated policy copy sitting later in the prompt."""
        user = (
            "Request: the app keeps crashing when I try to log in\n\n"
            "Classification: {\"category\": \"bug\"}\n\n"
            "Retrieved context:\n- (0.51) Refund Policy: fees are non-refundable once onboarding starts."
        )
        _, _, structured = generate_mock_response(
            system="reason", user=user, tools=None, response_schema=ReasoningOutput
        )
        out = ReasoningOutput.model_validate(structured)
        assert out.analysis.count("bug") == 1 or "bug" in out.analysis
        assert "billing" not in out.analysis

    def test_produces_candidate_tools(self):
        _, _, structured = generate_mock_response(
            system="reason", user="Request: my invoice was charged twice", tools=None, response_schema=ReasoningOutput
        )
        out = ReasoningOutput.model_validate(structured)
        assert out.needs_tools is True
        assert len(out.candidate_tools) > 0


class TestGenerateMockResponseReview:
    def test_approves_by_default(self):
        _, _, structured = generate_mock_response(
            system="review", user="Proposed action: send an email", tools=None, response_schema=ReviewOutput
        )
        out = ReviewOutput.model_validate(structured)
        assert out.approved is True

    def test_rejects_on_marker_phrase(self):
        _, _, structured = generate_mock_response(
            system="review", user="please raise an error for this test", tools=None, response_schema=ReviewOutput
        )
        out = ReviewOutput.model_validate(structured)
        assert out.approved is False
        assert out.groundedness < 0.6


class TestGenerateMockResponseResponse:
    def test_message_does_not_leak_prompt_labels(self):
        """Regression: the response-generator prompt is
        "Original request: {text}\\nReasoning: ...\\n...". The customer-facing
        message must quote the underlying request, not the literal label."""
        user = "Original request: my invoice was charged twice\nReasoning: {}\nTool results: []\nReview feedback: {}"
        _, _, structured = generate_mock_response(
            system="respond", user=user, tools=None, response_schema=ResponseOutput
        )
        out = ResponseOutput.model_validate(structured)
        assert "Original request" not in out.message
        assert "my invoice was charged twice" in out.message


class TestGenerateMockResponseToolSelection:
    def test_selects_matching_tool_with_valid_args(self):
        tools = [
            {"type": "function", "function": {"name": "create_ticket", "description": "file a ticket"}},
            {"type": "function", "function": {"name": "send_email", "description": "send an email"}},
        ]
        content, tool_calls, structured = generate_mock_response(
            system="tool executor", user="Request: my app is broken, please file a ticket", tools=tools,
            response_schema=None,
        )
        assert structured is None
        assert len(tool_calls) >= 1
        assert any(tc["name"] == "create_ticket" for tc in tool_calls)
        for tc in tool_calls:
            assert isinstance(tc["arguments"], dict)

    def test_falls_back_to_first_tool_when_no_keyword_match(self):
        tools = [{"type": "function", "function": {"name": "generate_report", "description": "a report"}}]
        _, tool_calls, _ = generate_mock_response(
            system="tool executor", user="Request: xyzzy plugh", tools=tools, response_schema=None
        )
        assert len(tool_calls) == 1
        assert tool_calls[0]["name"] == "generate_report"

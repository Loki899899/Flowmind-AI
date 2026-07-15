"""Unit tests for the tool registry — every tool an agent can call must
validate its arguments against its own schema and return a JSON-serializable
result. No DB or network involved — every executor here runs with no
ToolContext (or an empty one), so send_email/send_slack_message/
create_jira_ticket/create_zendesk_ticket all take their mock fallback path.
Their real-call path is covered separately in test_real_tool_executors.py."""
import pytest

from flowmind_tools import get_tool, list_tools, openai_tool_specs


EXPECTED_TOOL_KEYS = {
    "search_user",
    "create_ticket",
    "create_jira_ticket",
    "create_zendesk_ticket",
    "update_crm",
    "schedule_meeting",
    "send_email",
    "send_slack_message",
    "search_documentation",
    "create_invoice",
    "generate_report",
}


def test_all_eleven_tools_registered():
    keys = {t.key for t in list_tools()}
    assert keys == EXPECTED_TOOL_KEYS


def test_openai_tool_specs_shape():
    specs = openai_tool_specs()
    assert len(specs) == len(EXPECTED_TOOL_KEYS)
    for spec in specs:
        assert spec["type"] == "function"
        assert "name" in spec["function"]
        assert "parameters" in spec["function"]


def test_get_unknown_tool_returns_none():
    assert get_tool("does_not_exist") is None


class TestToolExecution:
    async def test_search_user_by_email(self):
        outcome = await get_tool("search_user").call({"query": "jane@acme.com"})
        assert outcome["result"]["total"] == 1
        assert outcome["result"]["matches"][0]["email"] == "jane@acme.com"
        assert outcome["latency_ms"] >= 0

    async def test_create_ticket_requires_subject_and_description(self):
        with pytest.raises(Exception):
            await get_tool("create_ticket").call({})

    async def test_create_ticket_success(self):
        outcome = await get_tool("create_ticket").call(
            {"subject": "App crash", "description": "It crashes on login", "priority": "high"}
        )
        result = outcome["result"]
        assert result["status"] == "open"
        assert result["priority"] == "high"
        assert result["ticket_id"].startswith("tkt_")

    async def test_update_crm(self):
        outcome = await get_tool("update_crm").call({"user_id": "usr_123", "fields": {"status": "escalated"}})
        assert outcome["result"]["updated_fields"] == ["status"]

    async def test_schedule_meeting_requires_at_least_one_attendee(self):
        with pytest.raises(Exception):
            await get_tool("schedule_meeting").call({"title": "Sync", "attendee_emails": []})

    async def test_schedule_meeting_success(self):
        outcome = await get_tool("schedule_meeting").call(
            {"title": "Sync", "attendee_emails": ["a@b.com"], "duration_minutes": 30}
        )
        result = outcome["result"]
        assert result["attendees"] == ["a@b.com"]
        assert result["event_id"].startswith("evt_")

    async def test_send_email(self):
        outcome = await get_tool("send_email").call({"to": "a@b.com", "subject": "Hi", "body": "body text"})
        assert outcome["result"]["status"] == "sent"
        assert outcome["result"]["live"] is False  # no gmail integration configured -> mock fallback

    async def test_send_slack_message_mock_fallback(self):
        outcome = await get_tool("send_slack_message").call({"text": "hello"})
        assert outcome["result"]["status"] == "posted"
        assert outcome["result"]["live"] is False

    async def test_create_jira_ticket_mock_fallback(self):
        outcome = await get_tool("create_jira_ticket").call(
            {"subject": "App crash", "description": "It crashes on login", "priority": "high"}
        )
        result = outcome["result"]
        assert result["status"] == "open"
        assert result["live"] is False
        assert result["ticket_id"].startswith("tkt_")

    async def test_create_zendesk_ticket_mock_fallback(self):
        outcome = await get_tool("create_zendesk_ticket").call(
            {"subject": "App crash", "description": "It crashes on login", "priority": "high"}
        )
        result = outcome["result"]
        assert result["status"] == "open"
        assert result["live"] is False
        assert result["ticket_id"].startswith("tkt_")

    async def test_search_documentation_default_fallback(self):
        outcome = await get_tool("search_documentation").call({"query": "refund policy", "top_k": 2})
        assert len(outcome["result"]["chunks"]) <= 2
        for chunk in outcome["result"]["chunks"]:
            assert 0 <= chunk["similarity"] <= 1

    async def test_create_invoice_totals_line_items(self):
        outcome = await get_tool("create_invoice").call(
            {
                "customer_email": "a@b.com",
                "line_items": [
                    {"description": "Item A", "quantity": 2, "unit_price_usd": 10.0},
                    {"description": "Item B", "quantity": 1, "unit_price_usd": 5.0},
                ],
            }
        )
        assert outcome["result"]["total_usd"] == 25.0

    async def test_generate_report_known_types(self):
        outcome = await get_tool("generate_report").call({"report_type": "ticket_volume", "period_days": 7})
        assert outcome["result"]["report_type"] == "ticket_volume"
        assert outcome["result"]["period_days"] == 7

    async def test_generate_report_rejects_unknown_type(self):
        with pytest.raises(Exception):
            await get_tool("generate_report").call({"report_type": "not_a_real_type"})

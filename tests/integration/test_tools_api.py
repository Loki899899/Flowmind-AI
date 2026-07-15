import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


class TestToolsApi:
    async def test_list_tools_returns_all_eleven(self, client: AsyncClient, auth_headers):
        res = await client.get("/api/tools", headers=auth_headers)
        assert res.status_code == 200
        keys = {t["key"] for t in res.json()}
        assert len(keys) == 11
        assert "create_ticket" in keys
        assert "send_slack_message" in keys
        assert "create_jira_ticket" in keys
        assert "create_zendesk_ticket" in keys

    async def test_invoke_tool_via_api(self, client: AsyncClient, auth_headers):
        res = await client.post(
            "/api/tools/create_ticket/invoke",
            json={"arguments": {"subject": "Test", "description": "A test ticket", "priority": "low"}},
            headers=auth_headers,
        )
        assert res.status_code == 200
        body = res.json()
        assert body["result"]["status"] == "open"
        assert body["latency_ms"] >= 0

    async def test_invoke_unknown_tool_404s(self, client: AsyncClient, auth_headers):
        res = await client.post("/api/tools/not_a_tool/invoke", json={"arguments": {}}, headers=auth_headers)
        assert res.status_code == 404

    async def test_invoke_with_invalid_arguments_422s(self, client: AsyncClient, auth_headers):
        res = await client.post(
            "/api/tools/schedule_meeting/invoke",
            json={"arguments": {"title": "x", "attendee_emails": []}},  # min_length=1 violated
            headers=auth_headers,
        )
        assert res.status_code == 422

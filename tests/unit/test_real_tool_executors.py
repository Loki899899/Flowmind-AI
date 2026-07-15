"""Verifies the "real" code path in send_email/send_slack_message/
create_jira_ticket/create_zendesk_ticket — the one that fires when a
ToolContext carries a connected integration's real credentials. No real
network calls: httpx/smtplib are monkeypatched so these stay fast, offline
unit tests while still proving the real path builds the right request."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from flowmind_tools import ToolContext, get_tool

pytestmark = pytest.mark.asyncio


class TestSendEmailRealPath:
    async def test_uses_real_smtp_when_gmail_configured(self):
        ctx = ToolContext(integrations={"gmail": {"email": "me@gmail.com", "app_password": "app-pass"}})
        with patch("flowmind_tools.implementations.send_email.smtplib.SMTP_SSL") as mock_smtp:
            instance = mock_smtp.return_value.__enter__.return_value
            outcome = await get_tool("send_email").call({"to": "a@b.com", "subject": "Hi", "body": "text"}, ctx)

        mock_smtp.assert_called_once_with("smtp.gmail.com", 465, timeout=10)
        instance.login.assert_called_once_with("me@gmail.com", "app-pass")
        instance.send_message.assert_called_once()
        assert outcome["result"]["live"] is True

    async def test_real_smtp_failure_raises(self):
        ctx = ToolContext(integrations={"gmail": {"email": "me@gmail.com", "app_password": "wrong"}})
        with patch("flowmind_tools.implementations.send_email.smtplib.SMTP_SSL", side_effect=OSError("auth failed")):
            with pytest.raises(OSError):
                await get_tool("send_email").call({"to": "a@b.com", "subject": "Hi", "body": "text"}, ctx)

    async def test_incomplete_gmail_config_falls_back_to_mock(self):
        ctx = ToolContext(integrations={"gmail": {"email": "me@gmail.com"}})  # missing app_password
        outcome = await get_tool("send_email").call({"to": "a@b.com", "subject": "Hi", "body": "text"}, ctx)
        assert outcome["result"]["live"] is False
        assert outcome["result"]["status"] == "sent"


class TestSendSlackMessageRealPath:
    async def test_posts_to_real_webhook_when_slack_configured(self):
        ctx = ToolContext(integrations={"slack": {"webhook_url": "https://hooks.slack.com/services/T/B/X"}})
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        with patch("flowmind_tools.implementations.send_slack_message.httpx.AsyncClient") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.post = AsyncMock(return_value=mock_response)
            outcome = await get_tool("send_slack_message").call({"text": "hello team"}, ctx)

        mock_client.post.assert_called_once_with(
            "https://hooks.slack.com/services/T/B/X", json={"text": "hello team"}
        )
        assert outcome["result"]["live"] is True

    async def test_no_slack_integration_falls_back_to_mock(self):
        outcome = await get_tool("send_slack_message").call({"text": "hello"}, ToolContext.empty())
        assert outcome["result"]["live"] is False
        assert outcome["result"]["status"] == "posted"


class TestCreateJiraTicketRealPath:
    async def test_creates_real_issue_when_jira_configured(self):
        ctx = ToolContext(
            integrations={
                "jira": {"domain": "acme.atlassian.net", "email": "a@acme.com", "api_token": "tok", "default_project_key": "SUP"}
            }
        )
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {"key": "SUP-42"}
        with patch("flowmind_tools.implementations.create_jira_ticket.httpx.AsyncClient") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.post = AsyncMock(return_value=mock_response)
            outcome = await get_tool("create_jira_ticket").call(
                {"subject": "Bug", "description": "Broken", "priority": "high"}, ctx
            )

        assert mock_client.post.call_args.kwargs["auth"] == ("a@acme.com", "tok")
        result = outcome["result"]
        assert result["live"] is True
        assert result["ticket_id"] == "SUP-42"
        assert result["url"] == "https://acme.atlassian.net/browse/SUP-42"

    async def test_missing_project_key_falls_back_to_mock(self):
        ctx = ToolContext(integrations={"jira": {"domain": "acme.atlassian.net", "email": "a@acme.com", "api_token": "tok"}})
        outcome = await get_tool("create_jira_ticket").call(
            {"subject": "Bug", "description": "Broken", "priority": "high"}, ctx
        )
        assert outcome["result"]["live"] is False


class TestCreateZendeskTicketRealPath:
    async def test_creates_real_ticket_when_zendesk_configured(self):
        ctx = ToolContext(
            integrations={"zendesk": {"subdomain": "acme", "email": "a@acme.com", "api_token": "tok"}}
        )
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {"ticket": {"id": 99}}
        with patch("flowmind_tools.implementations.create_zendesk_ticket.httpx.AsyncClient") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.post = AsyncMock(return_value=mock_response)
            outcome = await get_tool("create_zendesk_ticket").call(
                {"subject": "Bug", "description": "Broken", "priority": "high"}, ctx
            )

        assert mock_client.post.call_args.kwargs["auth"] == ("a@acme.com/token", "tok")
        result = outcome["result"]
        assert result["live"] is True
        assert result["ticket_id"] == "99"
        assert result["url"] == "https://acme.zendesk.com/agent/tickets/99"

    async def test_no_zendesk_integration_falls_back_to_mock(self):
        outcome = await get_tool("create_zendesk_ticket").call(
            {"subject": "Bug", "description": "Broken", "priority": "high"}, ToolContext.empty()
        )
        assert outcome["result"]["live"] is False

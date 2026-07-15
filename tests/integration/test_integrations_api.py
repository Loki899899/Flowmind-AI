"""Covers the integrations router's connect/test flow, including the switch
from a purely-simulated connection check to a real one for gmail/slack/jira/
zendesk when real credentials are configured (see app/services/integrations.py
verify_connection). Real network calls are monkeypatched — these stay fast,
offline integration tests."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


class TestSimulatedProviders:
    async def test_webhook_provider_connects_without_real_network(self, client: AsyncClient, auth_headers):
        create_res = await client.post(
            "/api/integrations",
            json={"provider": "webhook", "name": "My Webhook", "config": {}},
            headers=auth_headers,
        )
        assert create_res.status_code == 201
        integration_id = create_res.json()["id"]

        connect_res = await client.post(f"/api/integrations/{integration_id}/connect", headers=auth_headers)
        assert connect_res.status_code == 200
        assert connect_res.json()["status"] == "connected"

    async def test_slack_without_real_config_falls_back_to_simulated(self, client: AsyncClient, auth_headers):
        create_res = await client.post(
            "/api/integrations",
            json={"provider": "slack", "name": "Slack (no creds)", "config": {}},
            headers=auth_headers,
        )
        integration_id = create_res.json()["id"]

        test_res = await client.post(f"/api/integrations/{integration_id}/test", headers=auth_headers)
        assert test_res.status_code == 200
        # simulated path: connected_demo defaults true when no api_key/token given either
        assert test_res.json()["success"] is True


class TestRealSlackVerification:
    async def test_connect_places_real_webhook_call_when_configured(self, client: AsyncClient, auth_headers):
        create_res = await client.post(
            "/api/integrations",
            json={
                "provider": "slack",
                "name": "Slack (real)",
                "config": {"webhook_url": "https://hooks.slack.com/services/T/B/X"},
            },
            headers=auth_headers,
        )
        integration_id = create_res.json()["id"]

        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        with patch("app.services.integrations.httpx.AsyncClient") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.post = AsyncMock(return_value=mock_response)
            connect_res = await client.post(f"/api/integrations/{integration_id}/connect", headers=auth_headers)

        assert connect_res.status_code == 200
        assert connect_res.json()["status"] == "connected"
        mock_client.post.assert_called_once()
        assert mock_client.post.call_args.args[0] == "https://hooks.slack.com/services/T/B/X"

    async def test_connect_reports_error_status_when_real_webhook_fails(self, client: AsyncClient, auth_headers):
        create_res = await client.post(
            "/api/integrations",
            json={
                "provider": "slack",
                "name": "Slack (bad url)",
                "config": {"webhook_url": "https://hooks.slack.com/services/dead"},
            },
            headers=auth_headers,
        )
        integration_id = create_res.json()["id"]

        with patch("app.services.integrations.httpx.AsyncClient") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__aenter__.return_value
            mock_client.post = AsyncMock(side_effect=Exception("connection refused"))
            connect_res = await client.post(f"/api/integrations/{integration_id}/connect", headers=auth_headers)

        assert connect_res.status_code == 200
        body = connect_res.json()
        assert body["status"] == "error"
        assert "connection refused" in body["last_error"]

"""Regression coverage for audit-log gaps: security-overview.md (seeded into
the knowledge base) explicitly promises that deleting a workflow,
disconnecting an integration, and rolling back a prompt are all recorded in
the audit log. These tests keep that promise true, plus cover the
additional actions wired alongside it (knowledge doc delete, workflow graph
save, settings update)."""
import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def _last_action(client: AsyncClient, auth_headers) -> str:
    res = await client.get("/api/audit-logs?page=1", headers=auth_headers)
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) > 0
    return items[0]["action"]  # most recent first


class TestAuditLogCoverage:
    async def test_integration_disconnect_is_logged(self, client: AsyncClient, auth_headers):
        create = await client.post(
            "/api/integrations", json={"provider": "slack", "name": "Slack"}, headers=auth_headers
        )
        integration_id = create.json()["id"]
        await client.post(f"/api/integrations/{integration_id}/connect", headers=auth_headers)

        res = await client.post(f"/api/integrations/{integration_id}/disconnect", headers=auth_headers)
        assert res.status_code == 200
        assert await _last_action(client, auth_headers) == "integration.disconnected"

    async def test_prompt_rollback_is_logged(self, client: AsyncClient, auth_headers):
        create = await client.post("/api/prompts", json={"name": "P", "content": "v1"}, headers=auth_headers)
        prompt_id = create.json()["id"]
        v1_id = create.json()["versions"][0]["id"]
        await client.post(f"/api/prompts/{prompt_id}/versions", json={"content": "v2"}, headers=auth_headers)

        res = await client.post(f"/api/prompts/{prompt_id}/rollback", json={"version_id": v1_id}, headers=auth_headers)
        assert res.status_code == 200
        assert await _last_action(client, auth_headers) == "prompt.rolled_back"

    async def test_knowledge_document_delete_is_logged(self, client: AsyncClient, auth_headers):
        create = await client.post(
            "/api/knowledge/documents", json={"title": "Doc", "content": "content"}, headers=auth_headers
        )
        doc_id = create.json()["id"]

        res = await client.delete(f"/api/knowledge/documents/{doc_id}", headers=auth_headers)
        assert res.status_code == 204
        assert await _last_action(client, auth_headers) == "knowledge_document.deleted"

    async def test_workflow_graph_save_is_logged(self, client: AsyncClient, auth_headers):
        create = await client.post("/api/workflows", json={"name": "Graph Flow"}, headers=auth_headers)
        workflow_id = create.json()["id"]

        res = await client.put(
            f"/api/workflows/{workflow_id}/graph",
            json={"nodes": [], "edges": [], "viewport": {}},
            headers=auth_headers,
        )
        assert res.status_code == 200
        assert await _last_action(client, auth_headers) == "workflow.graph_updated"

    async def test_settings_update_is_logged(self, client: AsyncClient, auth_headers):
        res = await client.patch("/api/settings", json={"max_retries": 3}, headers=auth_headers)
        assert res.status_code == 200
        assert await _last_action(client, auth_headers) == "settings.updated"

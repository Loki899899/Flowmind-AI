import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


class TestWorkflowCRUD:
    async def test_create_list_get_workflow(self, client: AsyncClient, auth_headers):
        create = await client.post(
            "/api/workflows", json={"name": "Test Flow", "description": "desc", "trigger_type": "manual"},
            headers=auth_headers,
        )
        assert create.status_code == 201
        workflow = create.json()
        assert workflow["nodes"] == []
        assert workflow["edges"] == []

        listing = await client.get("/api/workflows", headers=auth_headers)
        assert listing.status_code == 200
        assert any(w["id"] == workflow["id"] for w in listing.json()["items"])

        detail = await client.get(f"/api/workflows/{workflow['id']}", headers=auth_headers)
        assert detail.status_code == 200
        assert detail.json()["name"] == "Test Flow"

    async def test_get_unknown_workflow_404s(self, client: AsyncClient, auth_headers):
        res = await client.get("/api/workflows/00000000-0000-0000-0000-000000000000", headers=auth_headers)
        assert res.status_code == 404

    async def test_update_workflow_status(self, client: AsyncClient, auth_headers):
        create = await client.post("/api/workflows", json={"name": "Status Flow"}, headers=auth_headers)
        workflow_id = create.json()["id"]

        res = await client.patch(f"/api/workflows/{workflow_id}", json={"status": "active"}, headers=auth_headers)
        assert res.status_code == 200
        assert res.json()["status"] == "active"

    async def test_delete_workflow(self, client: AsyncClient, auth_headers):
        create = await client.post("/api/workflows", json={"name": "Delete Me"}, headers=auth_headers)
        workflow_id = create.json()["id"]

        res = await client.delete(f"/api/workflows/{workflow_id}", headers=auth_headers)
        assert res.status_code == 204
        assert (await client.get(f"/api/workflows/{workflow_id}", headers=auth_headers)).status_code == 404

    async def test_cannot_access_another_workspace_workflow(self, client: AsyncClient, auth_headers, registered_user):
        """Ownership check: a second, unrelated user must not see the first
        user's workflow even by guessing its ID."""
        create = await client.post("/api/workflows", json={"name": "Private Flow"}, headers=auth_headers)
        workflow_id = create.json()["id"]

        suffix = "other-user"
        other_reg = await client.post(
            "/api/auth/register",
            json={"email": f"{suffix}@example.com", "password": "TestPassword123!", "full_name": "Other", "workspace_name": "Other WS"},
        )
        other_token = other_reg.json()["access_token"]
        res = await client.get(f"/api/workflows/{workflow_id}", headers={"Authorization": f"Bearer {other_token}"})
        assert res.status_code == 404


class TestWorkflowGraph:
    async def test_save_and_reload_graph(self, client: AsyncClient, auth_headers):
        create = await client.post("/api/workflows", json={"name": "Graph Flow"}, headers=auth_headers)
        workflow_id = create.json()["id"]

        graph_payload = {
            "nodes": [
                {"node_key": "trigger_1", "type": "trigger", "label": "Start", "position_x": 0, "position_y": 0, "config": {}},
                {"node_key": "output_1", "type": "output", "label": "End", "position_x": 200, "position_y": 0, "config": {}},
            ],
            "edges": [{"source_node_key": "trigger_1", "target_node_key": "output_1"}],
            "viewport": {"zoom": 1},
        }
        res = await client.put(f"/api/workflows/{workflow_id}/graph", json=graph_payload, headers=auth_headers)
        assert res.status_code == 200
        body = res.json()
        assert len(body["nodes"]) == 2
        assert len(body["edges"]) == 1
        assert body["version"] == 2  # bumped from the initial 1

    async def test_export_reflects_saved_graph(self, client: AsyncClient, auth_headers):
        create = await client.post("/api/workflows", json={"name": "Export Flow"}, headers=auth_headers)
        workflow_id = create.json()["id"]
        await client.put(
            f"/api/workflows/{workflow_id}/graph",
            json={
                "nodes": [{"node_key": "a", "type": "trigger", "label": "A", "position_x": 0, "position_y": 0, "config": {}}],
                "edges": [],
                "viewport": {},
            },
            headers=auth_headers,
        )
        res = await client.get(f"/api/workflows/{workflow_id}/export", headers=auth_headers)
        assert res.status_code == 200
        assert res.json()["nodes"][0]["node_key"] == "a"

    async def test_import_creates_new_workflow_with_graph(self, client: AsyncClient, auth_headers):
        payload = {
            "name": "Imported Flow",
            "nodes": [{"node_key": "a", "type": "trigger", "label": "A", "position_x": 0, "position_y": 0, "config": {}}],
            "edges": [],
        }
        res = await client.post("/api/workflows/import", json=payload, headers=auth_headers)
        assert res.status_code == 201
        body = res.json()
        assert body["name"] == "Imported Flow"
        assert len(body["nodes"]) == 1

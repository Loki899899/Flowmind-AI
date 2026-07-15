import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


class TestPrompts:
    async def test_create_prompt_seeds_version_one(self, client: AsyncClient, auth_headers):
        res = await client.post(
            "/api/prompts",
            json={"name": "Planner Prompt", "agent_role": "planner", "content": "You are the Planner Agent."},
            headers=auth_headers,
        )
        assert res.status_code == 201
        body = res.json()
        assert len(body["versions"]) == 1
        assert body["current_version_id"] == body["versions"][0]["id"]

    async def test_add_version_becomes_current(self, client: AsyncClient, auth_headers):
        create = await client.post(
            "/api/prompts", json={"name": "P", "content": "v1 content"}, headers=auth_headers
        )
        prompt_id = create.json()["id"]

        res = await client.post(
            f"/api/prompts/{prompt_id}/versions", json={"content": "v2 content", "change_note": "tweak"},
            headers=auth_headers,
        )
        assert res.status_code == 201
        body = res.json()
        assert len(body["versions"]) == 2
        current = next(v for v in body["versions"] if v["id"] == body["current_version_id"])
        assert current["content"] == "v2 content"

    async def test_rollback_to_earlier_version(self, client: AsyncClient, auth_headers):
        create = await client.post("/api/prompts", json={"name": "P", "content": "v1"}, headers=auth_headers)
        prompt_id = create.json()["id"]
        v1_id = create.json()["versions"][0]["id"]
        await client.post(f"/api/prompts/{prompt_id}/versions", json={"content": "v2"}, headers=auth_headers)

        res = await client.post(f"/api/prompts/{prompt_id}/rollback", json={"version_id": v1_id}, headers=auth_headers)
        assert res.status_code == 200
        assert res.json()["current_version_id"] == v1_id

    async def test_diff_between_versions(self, client: AsyncClient, auth_headers):
        create = await client.post("/api/prompts", json={"name": "P", "content": "line one"}, headers=auth_headers)
        prompt_id = create.json()["id"]
        await client.post(f"/api/prompts/{prompt_id}/versions", json={"content": "line two"}, headers=auth_headers)

        res = await client.get(f"/api/prompts/{prompt_id}/diff?from_version=1&to_version=2", headers=auth_headers)
        assert res.status_code == 200
        diff = res.json()["diff"]
        assert "-line one" in diff
        assert "+line two" in diff

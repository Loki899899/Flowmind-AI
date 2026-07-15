import uuid

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def _register(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "TestPassword123!", "full_name": email.split("@")[0], "workspace_name": "W"},
    )
    assert res.status_code == 201
    return res.json()["access_token"]


class TestMembers:
    async def test_owner_sees_self_on_list(self, client: AsyncClient, auth_headers):
        workspace_id = auth_headers["X-Workspace-Id"]
        res = await client.get(f"/api/workspaces/{workspace_id}/members", headers=auth_headers)
        assert res.status_code == 200
        members = res.json()
        assert len(members) == 1
        assert members[0]["role"] == "owner"

    async def test_add_existing_user_as_member(self, client: AsyncClient, auth_headers):
        workspace_id = auth_headers["X-Workspace-Id"]
        teammate_email = f"teammate-{uuid.uuid4().hex[:8]}@example.com"
        await _register(client, teammate_email)

        res = await client.post(
            f"/api/workspaces/{workspace_id}/members", json={"email": teammate_email, "role": "member"},
            headers=auth_headers,
        )
        assert res.status_code == 201
        assert res.json()["email"] == teammate_email
        assert res.json()["role"] == "member"

        listing = await client.get(f"/api/workspaces/{workspace_id}/members", headers=auth_headers)
        assert len(listing.json()) == 2

    async def test_add_nonexistent_email_404s(self, client: AsyncClient, auth_headers):
        workspace_id = auth_headers["X-Workspace-Id"]
        res = await client.post(
            f"/api/workspaces/{workspace_id}/members", json={"email": "nobody@nowhere.com", "role": "member"},
            headers=auth_headers,
        )
        assert res.status_code == 404

    async def test_add_duplicate_member_conflicts(self, client: AsyncClient, auth_headers):
        workspace_id = auth_headers["X-Workspace-Id"]
        teammate_email = f"dupe-member-{uuid.uuid4().hex[:8]}@example.com"
        await _register(client, teammate_email)

        first = await client.post(
            f"/api/workspaces/{workspace_id}/members", json={"email": teammate_email, "role": "member"},
            headers=auth_headers,
        )
        assert first.status_code == 201
        second = await client.post(
            f"/api/workspaces/{workspace_id}/members", json={"email": teammate_email, "role": "admin"},
            headers=auth_headers,
        )
        assert second.status_code == 409

    async def test_non_manager_cannot_add_members(self, client: AsyncClient, auth_headers):
        workspace_id = auth_headers["X-Workspace-Id"]
        member_email = f"viewer-{uuid.uuid4().hex[:8]}@example.com"
        member_token = await _register(client, member_email)
        await client.post(
            f"/api/workspaces/{workspace_id}/members", json={"email": member_email, "role": "viewer"},
            headers=auth_headers,
        )

        viewer_headers = {"Authorization": f"Bearer {member_token}", "X-Workspace-Id": workspace_id}
        res = await client.post(
            f"/api/workspaces/{workspace_id}/members",
            json={"email": f"someone-{uuid.uuid4().hex[:8]}@example.com", "role": "member"},
            headers=viewer_headers,
        )
        assert res.status_code == 403

    async def test_update_member_role(self, client: AsyncClient, auth_headers):
        workspace_id = auth_headers["X-Workspace-Id"]
        teammate_email = f"promote-{uuid.uuid4().hex[:8]}@example.com"
        await _register(client, teammate_email)
        added = await client.post(
            f"/api/workspaces/{workspace_id}/members", json={"email": teammate_email, "role": "member"},
            headers=auth_headers,
        )
        member_id = added.json()["id"]

        res = await client.patch(
            f"/api/workspaces/{workspace_id}/members/{member_id}", json={"role": "admin"}, headers=auth_headers
        )
        assert res.status_code == 200
        assert res.json()["role"] == "admin"

    async def test_cannot_remove_last_owner(self, client: AsyncClient, auth_headers):
        workspace_id = auth_headers["X-Workspace-Id"]
        members = (await client.get(f"/api/workspaces/{workspace_id}/members", headers=auth_headers)).json()
        owner_id = members[0]["id"]

        res = await client.delete(f"/api/workspaces/{workspace_id}/members/{owner_id}", headers=auth_headers)
        assert res.status_code == 400

    async def test_remove_member(self, client: AsyncClient, auth_headers):
        workspace_id = auth_headers["X-Workspace-Id"]
        teammate_email = f"remove-{uuid.uuid4().hex[:8]}@example.com"
        await _register(client, teammate_email)
        added = await client.post(
            f"/api/workspaces/{workspace_id}/members", json={"email": teammate_email, "role": "member"},
            headers=auth_headers,
        )
        member_id = added.json()["id"]

        res = await client.delete(f"/api/workspaces/{workspace_id}/members/{member_id}", headers=auth_headers)
        assert res.status_code == 204

        listing = await client.get(f"/api/workspaces/{workspace_id}/members", headers=auth_headers)
        assert len(listing.json()) == 1

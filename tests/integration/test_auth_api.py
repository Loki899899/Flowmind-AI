import uuid

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


class TestRegisterAndLogin:
    async def test_register_creates_workspace_and_returns_tokens(self, client: AsyncClient):
        suffix = uuid.uuid4().hex[:8]
        res = await client.post(
            "/api/auth/register",
            json={
                "email": f"reg-{suffix}@example.com",
                "password": "TestPassword123!",
                "full_name": "Reg User",
                "workspace_name": "Reg Workspace",
            },
        )
        assert res.status_code == 201
        body = res.json()
        assert "access_token" in body
        assert "refresh_token" in body

    async def test_register_duplicate_email_conflicts(self, client: AsyncClient):
        email = f"dupe-{uuid.uuid4().hex[:8]}@example.com"
        payload = {"email": email, "password": "TestPassword123!", "full_name": "Dupe", "workspace_name": "W"}
        first = await client.post("/api/auth/register", json=payload)
        assert first.status_code == 201
        second = await client.post("/api/auth/register", json=payload)
        assert second.status_code == 409

    async def test_login_wrong_password_rejected(self, client: AsyncClient):
        email = f"login-{uuid.uuid4().hex[:8]}@example.com"
        await client.post(
            "/api/auth/register",
            json={"email": email, "password": "CorrectPassword123!", "full_name": "L", "workspace_name": "W"},
        )
        res = await client.post("/api/auth/login", json={"email": email, "password": "WrongPassword"})
        assert res.status_code == 401

    async def test_login_correct_password_succeeds(self, client: AsyncClient):
        email = f"login-ok-{uuid.uuid4().hex[:8]}@example.com"
        await client.post(
            "/api/auth/register",
            json={"email": email, "password": "CorrectPassword123!", "full_name": "L", "workspace_name": "W"},
        )
        res = await client.post("/api/auth/login", json={"email": email, "password": "CorrectPassword123!"})
        assert res.status_code == 200
        assert "access_token" in res.json()


class TestMe:
    async def test_me_requires_auth(self, client: AsyncClient):
        res = await client.get("/api/auth/me")
        assert res.status_code == 401

    async def test_me_returns_user_and_workspace(self, client: AsyncClient, registered_user):
        access_token, workspace_id = registered_user
        res = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {access_token}"})
        assert res.status_code == 200
        body = res.json()
        assert body["user"]["email"]
        assert body["workspaces"][0]["id"] == workspace_id
        assert body["workspaces"][0]["role"] == "owner"


class TestRefresh:
    async def test_refresh_issues_new_tokens(self, client: AsyncClient):
        email = f"refresh-{uuid.uuid4().hex[:8]}@example.com"
        reg = await client.post(
            "/api/auth/register",
            json={"email": email, "password": "TestPassword123!", "full_name": "R", "workspace_name": "W"},
        )
        refresh_token = reg.json()["refresh_token"]
        res = await client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
        assert res.status_code == 200
        assert res.json()["access_token"] != reg.json()["access_token"]

    async def test_refresh_with_garbage_token_rejected(self, client: AsyncClient):
        res = await client.post("/api/auth/refresh", json={"refresh_token": "not-a-real-token"})
        assert res.status_code == 401

    async def test_refresh_with_access_token_rejected(self, client: AsyncClient, registered_user):
        """An access token must not work where a refresh token is expected."""
        access_token, _ = registered_user
        res = await client.post("/api/auth/refresh", json={"refresh_token": access_token})
        assert res.status_code == 401

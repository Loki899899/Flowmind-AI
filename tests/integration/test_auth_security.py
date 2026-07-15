"""Covers the auth-security gaps closed after the earlier audit: refresh-token
revocation on logout, one-time-use rotation on /refresh, and the
forgot/reset-password flow (including that a reset kills existing sessions)."""
import uuid

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def _register(client: AsyncClient) -> dict:
    suffix = uuid.uuid4().hex[:8]
    payload = {
        "email": f"security-{suffix}@example.com",
        "password": "TestPassword123!",
        "full_name": "Security Test",
        "workspace_name": f"Security WS {suffix}",
    }
    res = await client.post("/api/auth/register", json=payload)
    assert res.status_code == 201, res.text
    tokens = res.json()
    return {**payload, **tokens}


class TestLogout:
    async def test_logout_revokes_refresh_token(self, client: AsyncClient):
        user = await _register(client)
        logout_res = await client.post("/api/auth/logout", json={"refresh_token": user["refresh_token"]})
        assert logout_res.status_code == 204

        refresh_res = await client.post("/api/auth/refresh", json={"refresh_token": user["refresh_token"]})
        assert refresh_res.status_code == 401

    async def test_logout_with_already_invalid_token_is_idempotent(self, client: AsyncClient):
        res = await client.post("/api/auth/logout", json={"refresh_token": "not-a-real-token"})
        assert res.status_code == 204


class TestRefreshRotation:
    async def test_refresh_token_is_single_use(self, client: AsyncClient):
        user = await _register(client)
        first = await client.post("/api/auth/refresh", json={"refresh_token": user["refresh_token"]})
        assert first.status_code == 200

        replay = await client.post("/api/auth/refresh", json={"refresh_token": user["refresh_token"]})
        assert replay.status_code == 401

    async def test_new_refresh_token_from_rotation_still_works(self, client: AsyncClient):
        user = await _register(client)
        first = await client.post("/api/auth/refresh", json={"refresh_token": user["refresh_token"]})
        new_refresh = first.json()["refresh_token"]

        second = await client.post("/api/auth/refresh", json={"refresh_token": new_refresh})
        assert second.status_code == 200


class TestForgotAndResetPassword:
    async def test_forgot_password_always_returns_generic_message(self, client: AsyncClient):
        known = await _register(client)
        known_res = await client.post("/api/auth/forgot-password", json={"email": known["email"]})
        unknown_res = await client.post("/api/auth/forgot-password", json={"email": "nobody-at-all@example.com"})

        assert known_res.status_code == 202
        assert unknown_res.status_code == 202
        assert known_res.json() == unknown_res.json()

    async def test_reset_password_changes_password_and_kills_existing_sessions(self, client: AsyncClient):
        from app.security import create_reset_token

        user = await _register(client)
        me_before = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {user['access_token']}"})
        assert me_before.status_code == 200
        user_id = me_before.json()["user"]["id"]

        reset_token = create_reset_token(user_id)
        reset_res = await client.post(
            "/api/auth/reset-password", json={"token": reset_token, "new_password": "NewPassword456!"}
        )
        assert reset_res.status_code == 200

        # old access token minted before the reset must now be rejected
        stale_me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {user['access_token']}"})
        assert stale_me.status_code == 401

        # old password no longer works, new one does
        old_login = await client.post("/api/auth/login", json={"email": user["email"], "password": user["password"]})
        assert old_login.status_code == 401

        new_login = await client.post(
            "/api/auth/login", json={"email": user["email"], "password": "NewPassword456!"}
        )
        assert new_login.status_code == 200

    async def test_reset_token_is_single_use(self, client: AsyncClient):
        from app.security import create_reset_token

        user = await _register(client)
        me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {user['access_token']}"})
        user_id = me.json()["user"]["id"]

        reset_token = create_reset_token(user_id)
        first = await client.post(
            "/api/auth/reset-password", json={"token": reset_token, "new_password": "FirstReset123!"}
        )
        assert first.status_code == 200

        replay = await client.post(
            "/api/auth/reset-password", json={"token": reset_token, "new_password": "SecondReset123!"}
        )
        assert replay.status_code == 401

    async def test_reset_password_rejects_garbage_token(self, client: AsyncClient):
        res = await client.post(
            "/api/auth/reset-password", json={"token": "not-a-real-token", "new_password": "Whatever123!"}
        )
        assert res.status_code == 401

    async def test_reset_password_rejects_short_new_password(self, client: AsyncClient):
        from app.security import create_reset_token

        user = await _register(client)
        me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {user['access_token']}"})
        reset_token = create_reset_token(me.json()["user"]["id"])

        res = await client.post("/api/auth/reset-password", json={"token": reset_token, "new_password": "short"})
        assert res.status_code == 422


class TestPasswordValidation:
    async def test_register_rejects_short_password(self, client: AsyncClient):
        res = await client.post(
            "/api/auth/register",
            json={
                "email": f"shortpw-{uuid.uuid4().hex[:8]}@example.com",
                "password": "short",
                "full_name": "Short PW",
                "workspace_name": "Short PW WS",
            },
        )
        assert res.status_code == 422

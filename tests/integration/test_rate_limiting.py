"""The rate limiter is disabled for the rest of the integration suite (see
conftest.py — registering dozens of users per run would trip it on unrelated
tests), so it gets its own dedicated coverage here with it turned back on."""
import uuid

import pytest
from httpx import AsyncClient

from app.rate_limit import limiter

pytestmark = pytest.mark.asyncio


@pytest.fixture
def rate_limiter_enabled():
    limiter.enabled = True
    limiter.reset()  # clear any counters left over from other tests
    yield
    limiter.reset()
    limiter.enabled = False


class TestRateLimiting:
    async def test_login_is_rate_limited_after_ten_attempts(self, client: AsyncClient, rate_limiter_enabled):
        statuses = []
        for _ in range(12):
            res = await client.post(
                "/api/auth/login", json={"email": "nobody@example.com", "password": "wrong"}
            )
            statuses.append(res.status_code)
        assert 429 in statuses
        # everything before the limit kicked in should be a normal auth failure, not a crash
        assert all(s in (401, 429) for s in statuses)

    async def test_register_is_rate_limited_after_five_attempts(self, client: AsyncClient, rate_limiter_enabled):
        statuses = []
        for _ in range(7):
            suffix = uuid.uuid4().hex[:8]
            res = await client.post(
                "/api/auth/register",
                json={
                    "email": f"ratelimit-{suffix}@example.com",
                    "password": "TestPassword123!",
                    "full_name": "R",
                    "workspace_name": "W",
                },
            )
            statuses.append(res.status_code)
        assert 429 in statuses

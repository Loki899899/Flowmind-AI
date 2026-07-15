"""Integration test fixtures — these hit a real Postgres (with pgvector)
over the actual FastAPI app via ASGI transport (no live server needed).
Skipped entirely unless TEST_DATABASE_URL is set, since there's no way to
exercise auth/CRUD/RAG endpoints without a real database.

Run against a throwaway database, e.g.:
    docker run -d --name flowmind-test-pg -p 55433:5432 \\
      -e POSTGRES_USER=flowmind -e POSTGRES_PASSWORD=flowmind -e POSTGRES_DB=flowmind_test \\
      pgvector/pgvector:pg16
    docker exec flowmind-test-pg psql -U flowmind -d flowmind_test -c "CREATE EXTENSION vector;"
    export TEST_DATABASE_URL=postgresql+asyncpg://flowmind:flowmind@localhost:55433/flowmind_test
    pytest tests/integration
"""
import os
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL not set — skipping DB-backed integration tests"
)


def _configure_env() -> None:
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    os.environ["SECRET_KEY"] = "test-secret"
    os.environ["MOCK_LLM"] = "true"
    os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

    # flowmind_db caches its engine/sessionmaker as module globals keyed off
    # whatever DATABASE_URL was read on first use; reset them so this
    # process's test DB actually takes effect instead of a stale default.
    import flowmind_db.base as db_base

    db_base._engine = None
    db_base._session_factory = None

    # Same story as the DB engine above: a redis client is bound to the
    # event loop it was created on, and pytest-asyncio gives each test a
    # fresh loop — reusing the client across tests raises "Event loop is
    # closed" on the second test that touches it.
    import app.token_blacklist as token_blacklist

    token_blacklist._client = None

    # The suite registers dozens of users (every test using `auth_headers`
    # does), which would blow through the real 5/minute register limit
    # within seconds and fail unrelated tests. Rate limiting itself is
    # covered by its own dedicated test below with the limiter re-enabled.
    from app.rate_limit import limiter

    limiter.enabled = False

    from app.config import get_settings

    get_settings.cache_clear()


@pytest_asyncio.fixture(scope="session")
async def _schema():
    if not TEST_DATABASE_URL:
        yield
        return
    _configure_env()
    import flowmind_db.models  # noqa: F401 — registers all tables on Base
    from flowmind_db.base import Base
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def client(_schema):
    _configure_env()
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def registered_user(client: AsyncClient):
    """Registers a fresh user + workspace and returns (access_token, workspace_id)."""
    suffix = uuid.uuid4().hex[:8]
    payload = {
        "email": f"test-{suffix}@example.com",
        "password": "TestPassword123!",
        "full_name": "Test User",
        "workspace_name": f"Test Workspace {suffix}",
    }
    res = await client.post("/api/auth/register", json=payload)
    assert res.status_code == 201, res.text
    tokens = res.json()

    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    workspace_id = me.json()["workspaces"][0]["id"]

    return tokens["access_token"], workspace_id


@pytest_asyncio.fixture
async def auth_headers(registered_user):
    access_token, workspace_id = registered_user
    return {"Authorization": f"Bearer {access_token}", "X-Workspace-Id": workspace_id}

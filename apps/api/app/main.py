import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

# Uvicorn configures its own "uvicorn"/"uvicorn.access" loggers but leaves the
# root logger at WARNING with no handler — app-level logger.info calls (e.g.
# the mocked password-reset "email" in routers/auth.py) would silently vanish
# without this.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
from fastapi.middleware.cors import CORSMiddleware
from flowmind_db import get_session_factory
from flowmind_tools.implementations.search_documentation import DocChunk, set_search_backend
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import get_settings
from app.context import current_workspace_id
from app.rate_limit import limiter
from app.routers import (
    analytics,
    audit_logs,
    auth,
    events,
    evaluations,
    executions,
    integrations,
    knowledge,
    prompts,
    settings as settings_router,
    tools,
    webhooks,
    workflows,
    workspaces,
)
from app.services import rag


async def _kb_search_backend(query: str, top_k: int) -> list[DocChunk]:
    workspace_id = current_workspace_id.get()
    if not workspace_id:
        return []
    factory = get_session_factory()
    async with factory() as db:
        results = await rag.search(db, workspace_id=uuid.UUID(workspace_id), query=query, top_k=top_k)
    return [
        DocChunk(document_title=r["document_title"], chunk_text=r["chunk_text"], similarity=r["similarity"])
        for r in results
    ]


@asynccontextmanager
async def lifespan(app: FastAPI):
    set_search_backend(_kb_search_backend)
    yield


_settings = get_settings()
_is_production = _settings.environment == "production"

app = FastAPI(
    title="FlowMind AI API",
    description="Enterprise workflow automation platform with multi-agent AI orchestration.",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if _is_production else "/docs",
    redoc_url=None if _is_production else "/redoc",
    openapi_url=None if _is_production else "/openapi.json",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_router = APIRouter(prefix="/api")
for router in (
    auth.router,
    workspaces.router,
    audit_logs.router,
    integrations.router,
    workflows.router,
    executions.router,
    events.router,
    prompts.router,
    knowledge.router,
    tools.router,
    evaluations.router,
    analytics.router,
    settings_router.router,
    webhooks.router,
):
    api_router.include_router(router)

app.include_router(api_router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}

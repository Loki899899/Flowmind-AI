# FlowMind AI

Enterprise workflow and integration platform. Connects CRM, ticketing, email,
calendar, billing, and knowledge-base systems, and automates work with a
multi-agent LangGraph pipeline instead of static if-this-then-that rules.

Not a chatbot — an event-driven orchestration platform. A webhook (or a
manual trigger) fires a workflow; a graph of specialized agents (Planner,
Retriever, Reasoning, Tool Executor, Reviewer, Response Generator, Memory)
plans the response, retrieves grounding context from a pgvector knowledge
base, calls real tools, reviews its own output, and only then responds.

## Architecture

```
┌─────────────┐      ┌──────────────────────────────┐      ┌─────────────┐
│  apps/web    │◄────►│           apps/api            │◄────►│  Postgres   │
│  Next.js 15  │ REST │  FastAPI · SQLAlchemy (async)  │      │  + pgvector │
│  React Flow  │  SSE │                                │      └─────────────┘
│  TanStack Q. │      │  ┌──────────────────────────┐  │
│  Zustand     │      │  │  workflow_engine.py       │  │      ┌─────────────┐
└─────────────┘      │  │  topo-sorts nodes, runs    │  │◄────►│    Redis    │
                       │  │  tool/condition/approval/  │  │      │ (broker +   │
                       │  │  delay/llm nodes           │  │      │  result +   │
                       │  └────────────┬───────────────┘  │      │  cache)     │
                       └───────────────┼──────────────────┘      └──────┬──────┘
                                       │                                 │
                          ┌────────────▼────────────┐          ┌────────▼────────┐
                          │   packages/agents        │          │  Celery worker   │
                          │   LangGraph StateGraph:   │◄────────►│  runs workflow_  │
                          │   Planner→Retriever→      │          │  engine off the  │
                          │   Reasoning→ToolExecutor→ │          │  request path    │
                          │   Reviewer→Response→Memory│          └──────────────────┘
                          └────────────┬──────────────┘
                                       │ calls
                          ┌────────────▼──────────────┐
                          │   packages/tools           │
                          │   8 tools, JSON-schema      │
                          │   params, mock executors    │
                          └────────────────────────────┘
```

**packages/db** — SQLAlchemy models (20 tables) + Alembic migrations, shared
by the API and the Celery worker. pgvector-backed `embeddings` table.

**packages/tools** — the 8 tools agents can call (`search_user`,
`create_ticket`, `update_crm`, `schedule_meeting`, `send_email`,
`search_documentation`, `create_invoice`, `generate_report`), each with a
Pydantic parameter schema (→ OpenAI-compatible function-calling spec) and a
deterministic mock executor.

**packages/agents** — the LangGraph pipeline. `llm.py` wraps any
OpenAI-compatible chat endpoint (OpenAI, or Gemini via its OpenAI-compat
layer); when no API key is configured (`MOCK_LLM=true`, the default), a
deterministic mock engine (`mock_engine.py`) produces schema-valid,
semantically plausible output for every agent role — including picking real
tools with real arguments — so the entire product runs offline for $0.

**apps/api** — FastAPI. `workflow_engine.py` is the core: it topologically
sorts a workflow's nodes/edges and executes each by type (`trigger`,
`webhook`, `llm`, `condition`, `tool`, `database`, `email`, `slack`,
`human_approval`, `loop`, `delay`, `output`). An `llm` node runs the entire
7-agent LangGraph pipeline as one atomic step and fans its internal trace out
into per-agent `ExecutionStep` rows. `human_approval` pauses the run
(`WAITING_APPROVAL`) and resumes from exactly where it left off once
approved — including correctly replaying which branch of a preceding
`condition` node was taken, so a resumed run doesn't re-evaluate both sides.

**apps/web** — Next.js 15 App Router, TypeScript, Tailwind v4, TanStack
Query, Zustand (persisted auth), Framer Motion, React Flow (workflow
builder + read-only AI Trace graph), Recharts (analytics), cmdk (⌘K command
palette). Dark glassmorphism UI with a magenta accent.

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | Next.js 15, React, TypeScript, Tailwind v4, React Flow, TanStack Query, Zustand, Framer Motion |
| Backend | FastAPI, Python 3.12, SQLAlchemy (async), Alembic, Celery |
| Database | PostgreSQL 16 + pgvector |
| Queue/cache | Redis (Celery broker + result backend) |
| AI | LangGraph, LangChain core, OpenAI-compatible chat + embeddings (OpenAI or Gemini), offline mock mode |
| Auth | JWT (access + refresh), bcrypt password hashing |

## Quick start (Docker)

```bash
cp .env.example .env        # defaults work out of the box in MOCK_LLM mode
docker compose up --build   # postgres, redis, migrate, seed, api, worker, web, nginx
```

`migrate` and `seed` are one-shot init containers — `api`/`worker` wait for
them (`service_completed_successfully`) before starting, so this single
command fully provisions the schema and demo data. `seed` no-ops on repeat
runs once the demo user exists. To re-run either standalone (e.g. after a
schema change): `docker compose run --rm migrate` / `docker compose run --rm seed`.

If you changed code and containers are stale, `--build` forces a rebuild;
add `--force-recreate` too if you only touched env vars.

- App: http://localhost:8080 (nginx, proxies `/` → web, `/api` → api)
- API docs: http://localhost:8000/docs
- Demo login: `admin@flowmind.ai` / `FlowMind123!`

## Quick start (local, no Docker)

Requires Python 3.12, Node 20+, a running Postgres 16 with the `vector`
extension, and Redis.

```bash
# Backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e packages/db -e packages/tools -e packages/agents -e apps/api

export DATABASE_URL_SYNC=postgresql+psycopg://flowmind:flowmind@localhost:5432/flowmind
(cd packages/db && alembic upgrade head)

export DATABASE_URL=postgresql+asyncpg://flowmind:flowmind@localhost:5432/flowmind
export REDIS_URL=redis://localhost:6379/0
export CELERY_BROKER_URL=redis://localhost:6379/1
export CELERY_RESULT_BACKEND=redis://localhost:6379/2
export MOCK_LLM=true SECRET_KEY=dev-secret

(cd apps/api && python -m app.seed)                                    # one-time
(cd apps/api && uvicorn app.main:app --reload --port 8000) &
(cd apps/api && celery -A app.worker worker --loglevel=info) &

# Frontend
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev -w apps/web
```

Open http://localhost:3000.

## Running tests

Backend unit tests (pure logic — mock LLM engine, workflow-engine topo sort
and condition evaluation, templating, tool registry — no DB, no network):

```bash
source .venv/bin/activate
pytest tests/unit
```

Backend integration tests (real Postgres+pgvector over the actual FastAPI
app via ASGI transport — auth, workflows, members, prompts, knowledge, tools
endpoints). Skipped automatically unless `TEST_DATABASE_URL` is set:

```bash
docker run -d --name flowmind-test-pg -p 55433:5432 \
  -e POSTGRES_USER=flowmind -e POSTGRES_PASSWORD=flowmind -e POSTGRES_DB=flowmind_test \
  pgvector/pgvector:pg16
docker exec flowmind-test-pg psql -U flowmind -d flowmind_test -c "CREATE EXTENSION vector;"
export TEST_DATABASE_URL=postgresql+asyncpg://flowmind:flowmind@localhost:55433/flowmind_test
pytest tests/integration
```

Frontend unit tests (`lib/utils` formatters, and the token-refresh flow in
`lib/api.ts` — deliberately covers the exact "corrupted token silently logs
the user out" regression this flow once shipped with):

```bash
npm run test -w apps/web
```

## Environment variables

See [`.env.example`](.env.example) for the full list. The important ones:

| Variable | Purpose |
|---|---|
| `MOCK_LLM` | `true` (default) runs every agent offline with deterministic responses — no API key, no cost. Set `false` and provide `OPENAI_API_KEY` (or point `OPENAI_BASE_URL` at Gemini's OpenAI-compat endpoint with `GEMINI_API_KEY`) for real model calls. |
| `DATABASE_URL` / `DATABASE_URL_SYNC` | Async (API/worker) and sync (Alembic) Postgres DSNs. |
| `SECRET_KEY` | JWT signing key — change for anything beyond local dev. |
| `EMBEDDING_DIM` | Must match the embedding model; the `embeddings` table's `vector` column is fixed at this width via migration. |

## Project layout

```
apps/
  web/            Next.js frontend
  api/            FastAPI app, Celery worker, seed script, markdown KB
packages/
  db/             SQLAlchemy models + Alembic migrations
  agents/         LangGraph pipeline, mock LLM engine, default prompts
  tools/          Tool registry + mock executors
  shared/         Canonical TS API types (spec for future non-web clients)
docker/
  nginx/          Reverse proxy config
  postgres/       pgvector extension init script
```

## What's mocked, and why

Every third-party integration (Gmail, Slack, Jira, CRM, PostgreSQL source,
REST API, Zendesk, Calendar, Billing) is simulated — connecting one performs
no real OAuth handshake, and its tools return deterministic, realistic-looking
data. This is by design: the product demonstrates the *orchestration* layer
(agents, tool-calling, event sourcing, workflow execution), not a specific
vendor's API client. Swapping a mock tool executor for a real API call is a
localized change in `packages/tools/flowmind_tools/implementations/`.

## Known simplifications

- **Loop nodes** report an iteration count and expose the first item as
  `loop_item` rather than re-executing the downstream subgraph N times.
- **Tool DB rows** (the `tools` table) are seeded for schema completeness,
  but the `/tools` API and the Tool Executor agent read from the in-process
  `flowmind_tools` registry, not the database — there's no per-workspace
  enable/disable of individual tools yet.
- **RAG search quality in MOCK_LLM mode** uses a deterministic hash-based
  pseudo-embedding (no real embedding model without an API key), so
  retrieval is structurally correct but not semantically meaningful offline.
  Set `MOCK_LLM=false` with a real `OPENAI_API_KEY` for genuine semantic
  search.
- **Workflow condition branching** supports a single `field op value`
  comparison per condition node (`eq`/`neq`/`gt`/`gte`/`lt`/`lte`/`contains`),
  not compound boolean expressions.
- **Rate limiting** (`slowapi` on `/auth/login`, `/auth/register`,
  `/auth/forgot-password`, `/auth/reset-password`) uses in-memory counters —
  fine for the single `api` replica in `docker-compose.yml`, but counters
  reset on restart and aren't shared across replicas if you scale `api`
  horizontally. Point `Limiter(storage_uri=...)` in `app/rate_limit.py` at
  Redis (already in the stack) if you do.
- **Password reset "email"** has no real mail transport — `/auth/forgot-password`
  logs the reset link via the API's logger instead of sending it, since the
  app's mocked integrations are per-workspace business tools (Slack, email
  threads), not system auth mail. Check `docker compose logs api` for the
  link in this demo.

## Future improvements

- Real OAuth flows behind a feature flag, alongside the mock connectors.
- Full loop-node subgraph re-execution with per-iteration trace rows.
- Semantic cache for repeated LLM calls (partially designed, not wired).
- WebSocket-based execution streaming as an alternative to the current
  polling-backed SSE endpoint, to remove the ~0.6s step-visibility latency.
- Per-workspace tool enable/disable backed by the `tools` table.
- Multi-tenant rate limiting and per-workspace API key storage with
  encryption at rest (see `packages/api/app/kb/security-overview.md`, the
  seeded KB doc that already documents this as a known gap).

## Screenshots

_Run the app locally and log in with the seeded demo account — every page
in this README's architecture diagram is live and connected to real data
the moment `docker compose up` finishes._

---

Built as a demonstration of production-grade multi-agent orchestration
architecture: event-driven design, resumable workflow execution, real
tool-calling with JSON schemas, and an offline-first mock LLM mode that
makes the whole system demoable with zero external dependencies.

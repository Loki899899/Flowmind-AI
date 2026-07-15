FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl \
    && rm -rf /var/lib/apt/lists/*

# Install the workspace packages in dependency order (db -> tools -> agents -> api)
COPY packages/db packages/db
COPY packages/tools packages/tools
COPY packages/agents packages/agents
COPY apps/api apps/api

RUN pip install --upgrade pip \
    && pip install -e packages/db -e packages/tools -e packages/agents -e apps/api

WORKDIR /build/apps/api

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

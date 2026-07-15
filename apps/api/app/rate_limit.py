"""In-process rate limiter for brute-force-sensitive endpoints (login,
register). In-memory storage is deliberate: this deployment runs a single
API container (see docker-compose.yml), so there's no multi-instance state
to share. If the API is ever scaled horizontally, swap to a Redis-backed
storage_uri here — the per-route @limiter.limit(...) decorators don't change."""
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

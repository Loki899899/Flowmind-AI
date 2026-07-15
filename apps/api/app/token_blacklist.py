from __future__ import annotations

import redis.asyncio as redis

from app.config import get_settings

_client: redis.Redis | None = None


def _get_client() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.from_url(get_settings().redis_url, decode_responses=True)
    return _client


async def revoke_jti(jti: str, ttl_seconds: int) -> None:
    """Blacklists a token's jti for ttl_seconds — pass the token's remaining
    lifetime so the blacklist entry never outlives the token it's blocking."""
    if ttl_seconds <= 0:
        return
    await _get_client().set(f"revoked:{jti}", "1", ex=ttl_seconds)


async def is_revoked(jti: str) -> bool:
    return bool(await _get_client().exists(f"revoked:{jti}"))

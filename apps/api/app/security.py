from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import bcrypt
from jose import JWTError, jwt

from app.config import get_settings

_BCRYPT_MAX_BYTES = 72  # bcrypt silently ignores input beyond this; reject longer passwords explicitly


def hash_password(password: str) -> str:
    encoded = password.encode("utf-8")
    if len(encoded) > _BCRYPT_MAX_BYTES:
        raise ValueError(f"Password must be at most {_BCRYPT_MAX_BYTES} bytes")
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def _create_token(subject: str, token_type: Literal["access", "refresh", "reset"], expires_delta: timedelta, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
        "jti": str(uuid.uuid4()),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: str, workspace_id: str | None = None, token_version: int = 0) -> str:
    settings = get_settings()
    extra = {"ver": token_version}
    if workspace_id:
        extra["workspace_id"] = workspace_id
    return _create_token(user_id, "access", timedelta(minutes=settings.jwt_access_ttl_minutes), extra)


def create_refresh_token(user_id: str, token_version: int = 0) -> str:
    settings = get_settings()
    return _create_token(user_id, "refresh", timedelta(days=settings.jwt_refresh_ttl_days), {"ver": token_version})


def create_reset_token(user_id: str) -> str:
    return _create_token(user_id, "reset", timedelta(minutes=30))


class TokenError(Exception):
    pass


def decode_token(token: str, expected_type: Literal["access", "refresh", "reset"] = "access") -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise TokenError(str(exc)) from exc
    if payload.get("type") != expected_type:
        raise TokenError(f"Expected {expected_type} token")
    return payload

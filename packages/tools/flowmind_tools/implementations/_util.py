"""Small helpers shared by mock tool executors — deterministic fake IDs/data
so demo runs are reproducible instead of pure `random`."""
import hashlib
from datetime import datetime, timedelta, timezone


def stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("::".join(parts).encode()).hexdigest()[:8]
    return f"{prefix}_{digest}"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def future_iso(minutes: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()

"""Lightweight in-memory rate limiting.

Used to throttle sensitive endpoints (login) against brute-force attempts.
This is a per-process sliding window: good for a single-worker deployment and
for the project demo. For a multi-worker / multi-instance production setup,
back it with a shared store (e.g. Redis) instead.
"""
import time
import threading
from fastapi import HTTPException, Request, status

from .config import settings

_lock = threading.Lock()
_hits: dict[str, list[float]] = {}


def _allow(key: str, limit: int, window: float) -> bool:
    now = time.monotonic()
    with _lock:
        recent = [t for t in _hits.get(key, []) if now - t < window]
        if len(recent) >= limit:
            _hits[key] = recent
            return False
        recent.append(now)
        _hits[key] = recent
        # opportunistic cleanup so the dict does not grow forever
        if len(_hits) > 4096:
            for k in [k for k, v in _hits.items() if not any(now - t < window for t in v)]:
                _hits.pop(k, None)
        return True


def login_rate_limit(request: Request) -> None:
    """Dependency: allow a limited number of login attempts per client IP."""
    ip = request.client.host if request.client else "unknown"
    if not _allow(f"login:{ip}", settings.nexis_login_max_attempts, settings.nexis_login_window_seconds):
        minutes = max(1, settings.nexis_login_window_seconds // 60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many login attempts. Try again in about {minutes} minute(s).",
        )

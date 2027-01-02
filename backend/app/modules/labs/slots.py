"""Shared start guard for every container-backed lab (general and Linux).

Two checks must be atomic with respect to other start requests: "this student has no
running lab" and "the host still has room". Creating a container takes a moment, so the
student is reserved first and the lock is released before Docker is called; starts by
different students therefore do not wait for each other.

Scope: one backend process, which is how the project runs Uvicorn. Running several
workers would need a database constraint instead.
"""

import threading
from contextlib import contextmanager

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.models import LabSession
from app.modules.deployments.router import max_labs

_lock = threading.Lock()
_starting: set[int] = set()


@contextmanager
def start_slot(db: Session, user_id: int):
    """Hold the user's single lab slot while the container and its row are created."""
    with _lock:
        if user_id in _starting:
            raise HTTPException(409, "A lab is already starting for this account.")
        existing = db.scalar(select(LabSession).where(
            LabSession.user_id == user_id, LabSession.status == "running"
        ))
        if existing:
            raise HTTPException(
                409,
                f"Lab session already running: {existing.id}. "
                "Stop it before starting another."
            )
        running = db.scalar(select(func.count(LabSession.id)).where(
            LabSession.status == "running"
        )) or 0
        if running + len(_starting) >= max_labs():
            raise HTTPException(503, "All lab slots are in use. Please try again later.")
        _starting.add(user_id)
    try:
        yield
    finally:
        with _lock:
            _starting.discard(user_id)

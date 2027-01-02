"""UNI-02 Linux lab lifecycle API (local integration prototype).

These routes never run a student-supplied command. Interactive commands go only through
the authenticated WebSocket in terminal.py, inside the student's own container.
"""

from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.models import Challenge, Event, LabSession, LinuxCheckpoint, User
from app.core.security import current_user
from app.modules.labs.slots import start_slot
from . import grader, service, terminal

router = APIRouter(tags=["Hussam | Linux Labs (Pilot)"])
router.include_router(terminal.router)
Stage = Literal["E2", "E3", "E4", "E5", "E6"]


def _get_session(db: Session, session_id: int, user: User) -> LabSession:
    session = db.get(LabSession, session_id)
    if session is None or (session.user_id != user.id and user.role != "instructor"):
        raise HTTPException(404, "Linux lab session not found")
    challenge = db.get(Challenge, session.challenge_id)
    if not challenge or challenge.image_name != service.IMAGE or challenge.category != "Linux":
        raise HTTPException(404, "Linux lab session not found")
    return session


def _active(db: Session, session: LabSession, client):
    if session.status != "running":
        raise HTTPException(409, f"Lab is {session.status}")
    if service.expired(session):
        service.remove_container(client, session)
        session.status = "expired"
        db.add(Event(user_id=session.user_id, challenge_id=session.challenge_id, kind="linux_lab_expired"))
        db.commit()
        raise HTTPException(410, "Linux lab session expired")
    return service.fetch_container(client, session)


def _expires_at(session: LabSession) -> str:
    return (service.aware(session.started_at) + timedelta(minutes=service.TTL_MINUTES)).isoformat()


def _records(db: Session, session_id: int) -> dict:
    rows = db.scalars(select(LinuxCheckpoint).where(LinuxCheckpoint.session_id == session_id)).all()
    return {row.stage: {"pass": row.passed, "me_sha256": row.me_sha256} for row in rows}


@router.get("/catalog")
def catalog(db: Session = Depends(get_db), user: User = Depends(current_user)):
    challenges = db.scalars(select(Challenge).where(
        Challenge.active.is_(True), Challenge.image_name == service.IMAGE,
        Challenge.category == "Linux"
    )).all()
    return [{"id": c.id, "title": c.title, "difficulty": c.difficulty,
             "points_proposed": c.points, "stages": list(grader.STAGES)} for c in challenges]


@router.get("/active")
def active(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The student's running Linux lab, so a closed tab or another browser can resume it."""
    session = db.scalar(
        select(LabSession).join(Challenge, LabSession.challenge_id == Challenge.id)
        .where(LabSession.user_id == user.id, LabSession.status == "running",
               Challenge.image_name == service.IMAGE, Challenge.category == "Linux")
        .order_by(LabSession.id.desc()).limit(1)
    )
    if session is None or service.expired(session):
        return None
    return {"session_id": session.id, "challenge_id": session.challenge_id,
            "expires_at": _expires_at(session)}


@router.post("/start/{challenge_id}", status_code=201)
def start(challenge_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    challenge = db.get(Challenge, challenge_id)
    if not challenge or not challenge.active or challenge.image_name != service.IMAGE or challenge.category != "Linux":
        raise HTTPException(404, "Approved Linux challenge not found")
    client = service.docker_client()
    service.cleanup_expired(db, client)
    with start_slot(db, user.id):
        container = service.create_container(client, user.id, challenge_id)
        try:
            session = LabSession(user_id=user.id, challenge_id=challenge_id,
                                 container_id=container.id, status="running")
            db.add(session)
            db.add(Event(user_id=user.id, challenge_id=challenge_id, kind="linux_lab_started"))
            db.commit()
            db.refresh(session)
        except Exception:
            try:
                container.remove(force=True)
            except Exception:
                service.log.exception("Orphaned Linux container after DB failure")
            raise
    return {"session_id": session.id, "status": session.status,
            "expires_at": _expires_at(session),
            "stages": list(grader.STAGES), "note": "Local sandbox pilot"}


@router.post("/{session_id}/check/{stage}")
def check(session_id: int, stage: Stage,
          db: Session = Depends(get_db), user: User = Depends(current_user)):
    session = _get_session(db, session_id, user)
    if session.user_id != user.id:  # Instructor may view/stop, but not grade for a student.
        raise HTTPException(403, "Only the session owner can submit checkpoints")
    client = service.docker_client()
    container = _active(db, session, client)
    previous = _records(db, session.id)
    if previous.get(stage, {}).get("pass") is True:
        return {"stage": stage, "pass": True, "already_passed": True,
                "points_new": 0, "note": "Checkpoint already accepted"}
    snap = service.snapshot(container)
    passed, note, digest = grader.evaluate(stage, snap, previous)
    record = db.scalar(select(LinuxCheckpoint).where(
        LinuxCheckpoint.session_id == session.id, LinuxCheckpoint.stage == stage
    ))
    if record is None:
        record = LinuxCheckpoint(session_id=session.id, stage=stage, passed=passed,
                                 me_sha256=digest if passed and stage == "E2" else None)
        db.add(record)
    else:
        record.passed = passed
        if passed and stage == "E2":
            record.me_sha256 = digest
    db.add(Event(user_id=user.id, challenge_id=session.challenge_id,
                 kind="linux_checkpoint_pass" if passed else "linux_checkpoint_fail"))
    db.commit()
    cleanup_pending = False
    if passed and stage == "E6":
        # Final checkpoint is persisted BEFORE teardown, so its evidence survives.
        try:
            service.remove_container(client, session)
        except HTTPException:
            # Leave the session 'running' for cleanup/retry; never claim teardown.
            service.log.exception("Completed UNI-02 session %s requires cleanup retry", session.id)
            cleanup_pending = True
        else:
            session.status = "completed"
            db.add(Event(user_id=session.user_id, challenge_id=session.challenge_id,
                         kind="linux_lab_completed"))
            db.commit()
    return {"stage": stage, "pass": passed, "already_passed": False,
            "points_new": grader.STAGE_POINTS if passed else 0, "note": note,
            "cleanup_pending": cleanup_pending}


@router.get("/{session_id}/progress")
def progress(session_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    session = _get_session(db, session_id, user)
    rows = _records(db, session.id)
    done = [stage for stage in grader.STAGES if rows.get(stage, {}).get("pass") is True]
    return {"session_id": session.id, "status": session.status,
            "completed": done, "points_proposed": len(done) * grader.STAGE_POINTS,
            "possible_points": len(grader.STAGES) * grader.STAGE_POINTS,
            "all_complete": len(done) == len(grader.STAGES),
            "note": "Pilot checkpoint points only; not integrated with official CTF Submission/leaderboard"}


@router.delete("/{session_id}")
def stop(session_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    session = _get_session(db, session_id, user)
    if session.status != "running":
        return {"status": session.status}
    client = service.docker_client()
    service.remove_container(client, session)  # On failure keep DB status as running.
    session.status = "stopped"
    db.add(Event(user_id=session.user_id, challenge_id=session.challenge_id, kind="linux_lab_stopped"))
    db.commit()
    return {"status": "stopped"}

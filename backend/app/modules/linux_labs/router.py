"""Linux lab lifecycle API (local integration prototype).

These routes never run a student-supplied command. Interactive commands go only through
the authenticated WebSocket in terminal.py, inside the student's own container.
"""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.models import Challenge, Event, LabSession, LinuxCheckpoint, User
from app.core.security import current_user
from app.modules.labs.slots import start_slot
from . import service, terminal
from .labs import LABS, Lab, lab_for
from .mentor import MENTORS

router = APIRouter(tags=["Hussam | Linux Labs (Pilot)"])
router.include_router(terminal.router)


def _get_session(db: Session, session_id: int, user: User) -> tuple[LabSession, Lab]:
    session = db.get(LabSession, session_id)
    if session is None or (session.user_id != user.id and user.role != "instructor"):
        raise HTTPException(404, "Linux lab session not found")
    lab = lab_for(db.get(Challenge, session.challenge_id))
    if lab is None:
        raise HTTPException(404, "Linux lab session not found")
    return session, lab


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
        Challenge.active.is_(True), Challenge.image_name.in_(LABS),
        Challenge.category == "Linux"
    )).all()
    return [{"id": c.id, "title": c.title, "description": c.description, "difficulty": c.difficulty,
             "points_proposed": c.points, "stages": lab.stages,
             "tasks": {checkpoint.id: checkpoint.task for checkpoint in lab.checkpoints},
             "samples": {checkpoint.id: checkpoint.sample for checkpoint in lab.checkpoints if checkpoint.sample},
             "practice": list(lab.practice), "mentor": c.title in MENTORS}
            for c in challenges for lab in (LABS[c.image_name],)]


@router.get("/active")
def active(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The student's running Linux lab, so a closed tab or another browser can resume it."""
    session = db.scalar(
        select(LabSession).join(Challenge, LabSession.challenge_id == Challenge.id)
        .where(LabSession.user_id == user.id, LabSession.status == "running",
               Challenge.image_name.in_(LABS), Challenge.category == "Linux")
        .order_by(LabSession.id.desc()).limit(1)
    )
    if session is None or service.expired(session):
        return None
    return {"session_id": session.id, "challenge_id": session.challenge_id,
            "expires_at": _expires_at(session)}


@router.post("/start/{challenge_id}", status_code=201)
def start(challenge_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    challenge = db.get(Challenge, challenge_id)
    lab = lab_for(challenge)
    if lab is None or not challenge.active:
        raise HTTPException(404, "Approved Linux challenge not found")
    client = service.docker_client()
    service.cleanup_expired(db, client)
    with start_slot(db, user.id):
        container = service.create_container(client, user.id, challenge_id, lab.image)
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
            "stages": lab.stages, "note": "Local sandbox pilot"}


@router.post("/{session_id}/check/{stage}")
def check(session_id: int, stage: str,
          db: Session = Depends(get_db), user: User = Depends(current_user)):
    session, lab = _get_session(db, session_id, user)
    if session.user_id != user.id:  # Instructor may view/stop, but not grade for a student.
        raise HTTPException(403, "Only the session owner can submit checkpoints")
    if stage not in lab.stages:
        raise HTTPException(422, "Unknown checkpoint for this lab")
    client = service.docker_client()
    container = _active(db, session, client)
    previous = _records(db, session.id)
    if previous.get(stage, {}).get("pass") is True:
        return {"stage": stage, "pass": True, "already_passed": True,
                "points_new": 0, "note": "Checkpoint already accepted"}
    snap = service.snapshot(container, lab.verifier)
    if lab.script_case and (case := lab.script_case(stage, previous)):
        snap["run"] = service.run_script(container, case) | {"case": case}
    passed, note, digest = lab.evaluate(stage, snap, previous)
    record = db.scalar(select(LinuxCheckpoint).where(
        LinuxCheckpoint.session_id == session.id, LinuxCheckpoint.stage == stage
    ))
    if record is None:
        record = LinuxCheckpoint(session_id=session.id, stage=stage, passed=passed,
                                 me_sha256=digest if passed else None)
        db.add(record)
    else:
        record.passed = passed
        if passed:
            record.me_sha256 = digest
    db.add(Event(user_id=user.id, challenge_id=session.challenge_id,
                 kind="linux_checkpoint_pass" if passed else "linux_checkpoint_fail"))
    db.commit()
    cleanup_pending = False
    if passed and stage == lab.stages[-1]:
        # Final checkpoint is persisted BEFORE teardown, so its evidence survives.
        try:
            service.remove_container(client, session)
        except HTTPException:
            # Leave the session 'running' for cleanup/retry; never claim teardown.
            service.log.exception("Completed Linux session %s requires cleanup retry", session.id)
            cleanup_pending = True
        else:
            session.status = "completed"
            db.add(Event(user_id=session.user_id, challenge_id=session.challenge_id,
                         kind="linux_lab_completed"))
            db.commit()
    return {"stage": stage, "pass": passed, "already_passed": False,
            "points_new": lab.points([stage]) if passed else 0, "note": note,
            "cleanup_pending": cleanup_pending}


@router.get("/{session_id}/progress")
def progress(session_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    session, lab = _get_session(db, session_id, user)
    rows = _records(db, session.id)
    done = [stage for stage in lab.stages if rows.get(stage, {}).get("pass") is True]
    return {"session_id": session.id, "status": session.status,
            "completed": done, "points_proposed": lab.points(done),
            "possible_points": lab.points(lab.stages),
            "all_complete": len(done) == len(lab.stages),
            "note": "Pilot checkpoint points only; not integrated with official CTF Submission/leaderboard"}


@router.delete("/{session_id}")
def stop(session_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    session, _ = _get_session(db, session_id, user)
    if session.status != "running":
        return {"status": session.status}
    client = service.docker_client()
    service.remove_container(client, session)  # On failure keep DB status as running.
    session.status = "stopped"
    db.add(Event(user_id=session.user_id, challenge_id=session.challenge_id, kind="linux_lab_stopped"))
    db.commit()
    return {"status": "stopped"}

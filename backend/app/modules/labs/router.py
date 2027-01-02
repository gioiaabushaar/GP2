
import asyncio
import logging
import os
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db, SessionLocal
from app.core.models import Challenge, LabSession, Event, User
from app.core.security import current_user
from app.core.config import settings
from app.modules.labs.slots import start_slot


log = logging.getLogger("nexis.labs")
router = APIRouter(tags=["Hussam | Docker Lab Management"])

# Only preapproved general lab images are allowed.
APPROVED_IMAGES = {"nexis-demo-lab:latest"}

# FR2: Automatic cleanup after the configured TTL.
LAB_TTL_MINUTES = int(
    os.getenv("NEXIS_LAB_TTL_MINUTES", "60")
)

REAPER_INTERVAL_SECONDS = int(
    os.getenv("NEXIS_REAPER_INTERVAL_SECONDS", "60")
)


def client_or_503():
    """Return the Docker client if Docker is enabled."""
    if not settings.nexis_allow_docker:
        raise HTTPException(
            503,
            "Docker lab execution disabled. "
            "Set NEXIS_ALLOW_DOCKER=true after building the demo image."
        )

    try:
        import docker

        client = docker.from_env()
        client.ping()
        return client

    except Exception as exc:
        raise HTTPException(
            503,
            "Docker Engine is not running or unavailable"
        ) from exc


def _aware(dt: datetime) -> datetime:
    """Treat naive SQLite datetimes as UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _remove_container(client, container_id: str) -> None:
    """
    Remove an approved general NEXIS container.

    Linux containers are managed separately by Linux Labs.
    Missing containers are treated as already removed.
    """
    from docker.errors import NotFound

    try:
        container = client.containers.get(container_id)

    except NotFound:
        return

    labels = container.labels or {}

    if labels.get("nexis.managed") != "true":
        raise HTTPException(
            403,
            "Not a managed NEXIS container"
        )

    if labels.get("nexis.module") == "linux":
        raise HTTPException(
            403,
            "Linux containers must be managed by Linux Labs"
        )

    try:
        container.remove(force=True)

    except NotFound:
        return


def reap_expired(db: Session, client) -> int:
    """
    Remove expired general lab sessions only.

    Linux Labs are excluded because they use their own
    container lifecycle and background cleanup service.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(
        minutes=LAB_TTL_MINUTES
    )

    reaped = 0

    sessions = db.scalars(
        select(LabSession)
        .join(
            Challenge,
            LabSession.challenge_id == Challenge.id
        )
        .where(
            LabSession.status == "running",
            Challenge.image_name.in_(APPROVED_IMAGES),
        )
    ).all()

    for session in sessions:
        if _aware(session.started_at) > cutoff:
            continue

        try:
            _remove_container(
                client,
                session.container_id
            )

        except Exception:
            log.exception(
                "Could not remove expired lab %s; it will be retried",
                session.id
            )
            continue

        session.status = "expired"

        db.add(
            Event(
                user_id=session.user_id,
                challenge_id=session.challenge_id,
                kind="lab_expired"
            )
        )

        reaped += 1

    if reaped:
        db.commit()

    return reaped


def _reap_if_docker_available(db: Session) -> None:
    """Run general cleanup when Docker is available."""
    if not settings.nexis_allow_docker:
        return

    try:
        reap_expired(
            db,
            client_or_503()
        )

    except Exception:
        log.exception("Expired-lab cleanup skipped")


@router.post("/start/{challenge_id}", status_code=201)
def start(
    challenge_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user)
):
    """Start an approved general Docker lab."""
    challenge = db.get(Challenge, challenge_id)

    if not challenge or not challenge.active:
        raise HTTPException(404, "Challenge not found")

    if challenge.image_name not in APPROVED_IMAGES:
        raise HTTPException(
            400,
            "Challenge image is not approved"
        )

    client = client_or_503()

    # Clean up expired general labs before starting a new one.
    reap_expired(db, client)

    # One active lab per student, and never more labs than the host can hold.
    with start_slot(db, user.id):
        started = time.monotonic()

        try:
            container = client.containers.run(
                challenge.image_name,
                detach=True,
                network_disabled=True,
                read_only=True,
                cap_drop=["ALL"],
                security_opt=["no-new-privileges:true"],
                mem_limit="128m",
                memswap_limit="128m",  # Same as mem_limit: no extra swap.
                nano_cpus=500_000_000,
                pids_limit=64,
                user="10001:10001",
                labels={
                    "nexis.managed": "true",
                    "nexis.user_id": str(user.id),
                    "nexis.module": "general",
                },
            )

        except Exception as exc:
            log.exception("Lab image failed to start")

            raise HTTPException(
                503,
                "Failed to start approved lab image. "
                "Run build-demo-lab.ps1 first."
            ) from exc

        provision_seconds = round(
            time.monotonic() - started,
            2
        )

        if provision_seconds > 30:
            log.warning(
                "Lab took %.1fs to start (FR1 target: 30s)",
                provision_seconds
            )

        try:
            session = LabSession(
                user_id=user.id,
                challenge_id=challenge.id,
                container_id=container.id,
                status="running"
            )

            db.add(session)

            db.add(
                Event(
                    user_id=user.id,
                    challenge_id=challenge.id,
                    kind="lab_started"
                )
            )

            db.commit()
            db.refresh(session)

            return {
                "session_id": session.id,
                "status": session.status,
                "container_id": container.id[:12],
                "provision_seconds": provision_seconds,
                "expires_in_minutes": LAB_TTL_MINUTES,
                "note": (
                    "Isolated offline demonstration container; "
                    "no network service is exposed."
                ),
            }

        except Exception:
            container.remove(force=True)
            raise


@router.get("/mine")
def mine(
    db: Session = Depends(get_db),
    user: User = Depends(current_user)
):
    """Return the user's lab sessions."""
    _reap_if_docker_available(db)

    sessions = db.scalars(
        select(LabSession)
        .where(LabSession.user_id == user.id)
        .order_by(LabSession.id.desc())
    ).all()

    return [
        {
            "id": session.id,
            "challenge_id": session.challenge_id,
            "status": session.status,
            "started_at": session.started_at,
            "expires_at": (
                _aware(session.started_at)
                + timedelta(minutes=LAB_TTL_MINUTES)
            ).isoformat(),
        }
        for session in sessions
    ]


@router.delete("/{session_id}")
def stop(
    session_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user)
):
    """
    Stop a general lab session only.

    Linux sessions must use their own lifecycle endpoint.
    """
    session = db.get(LabSession, session_id)

    if not session or (
        session.user_id != user.id
        and user.role != "instructor"
    ):
        raise HTTPException(
            404,
            "Lab session not found"
        )

    # Prevent the general API from managing Linux sessions.
    challenge = db.get(
        Challenge,
        session.challenge_id
    )

    if (
        not challenge
        or challenge.image_name not in APPROVED_IMAGES
    ):
        raise HTTPException(
            404,
            "General lab session not found"
        )

    if session.status != "running":
        return {"status": session.status}

    client = client_or_503()

    try:
        _remove_container(
            client,
            session.container_id
        )

    except HTTPException:
        raise

    except Exception as exc:
        log.exception(
            "Could not remove container for lab %s",
            session.id
        )

        raise HTTPException(
            503,
            "Could not stop the lab container. Please try again."
        ) from exc

    session.status = "stopped"

    db.add(
        Event(
            user_id=user.id,
            challenge_id=session.challenge_id,
            kind="lab_stopped"
        )
    )

    db.commit()

    return {"status": "stopped"}


def _reap_once() -> int:
    """Execute one general cleanup pass using its own DB session."""
    if not settings.nexis_allow_docker:
        return 0

    with SessionLocal() as db:
        return reap_expired(
            db,
            client_or_503()
        )


async def reaper_loop() -> None:
    """Periodically remove expired general lab containers."""
    while True:
        await asyncio.sleep(REAPER_INTERVAL_SECONDS)

        try:
            await asyncio.to_thread(_reap_once)

        except HTTPException:
            log.warning(
                "Reaper skipped: Docker unavailable"
            )

        except Exception:
            log.exception(
                "Background reaper pass failed; will retry"
            )

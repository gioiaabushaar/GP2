"""Container lifecycle and fixed-snapshot collection for the Linux labs.

Security boundary: Docker socket MUST NOT be exposed to students or the web UI.
This local integration is NOT a hardened multi-tenant code-execution service.
"""

import asyncio
import json
import logging
import threading
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select

from app.core.config import settings
from app.core.db import SessionLocal
from app.core.models import Challenge, Event, LabSession
from .labs import LABS, UNI02

IMAGE = UNI02.image
TTL_MINUTES = 60
REAPER_SECONDS = 60
STUDENT = "10001:10001"
# The verifier shares the student's group, so it can read the home directory, but has its
# own uid: a student process can then neither signal nor ptrace it, nor write to its output.
VERIFIER = "10002:10001"
# Student scripts are graded under a third uid. They can read the home directory but not
# write to it, and cannot touch the student's processes or the verifier.
SCRIPT_RUNNER = "10003:10001"
SCRIPT_SECONDS = 20  # The runner itself stops a script after 5 seconds.
SCRIPT_OUTPUT_BYTES = 65_536
log = logging.getLogger("nexis.linux_labs")


def docker_client():
    if not settings.nexis_allow_docker:
        raise HTTPException(503, "Docker is disabled by NEXIS_ALLOW_DOCKER")
    try:
        import docker
        client = docker.from_env(timeout=15)
        client.ping()
        return client
    except Exception as exc:
        log.warning("Docker connection unavailable: %s", type(exc).__name__)
        raise HTTPException(503, "Docker Engine is unavailable") from exc


def aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def expired(session: LabSession) -> bool:
    return datetime.now(timezone.utc) >= aware(session.started_at) + timedelta(minutes=TTL_MINUTES)


def create_container(client, user_id: int, challenge_id: int, image: str):
    """`image` must come from labs.LABS. Security settings are hardcoded, the same for every lab."""
    try:
        return client.containers.run(
            image, command=["sleep", "3900"], detach=True, auto_remove=True,
            init=True,  # Reaps processes left behind by terminal shells.
            network_disabled=True, read_only=True,
            cap_drop=["ALL"], security_opt=["no-new-privileges:true"],
            pids_limit=64, mem_limit="256m", memswap_limit="256m", nano_cpus=500_000_000,
            user=STUDENT, working_dir="/home/student",
            tmpfs={
                "/home/student": "rw,nosuid,nodev,noexec,size=64m,uid=10001,gid=10001,mode=0750",
                "/tmp": "rw,nosuid,nodev,noexec,size=16m,mode=1777",
            },
            labels={
                "nexis.managed": "true", "nexis.module": "linux",
                "nexis.user_id": str(user_id), "nexis.challenge_id": str(challenge_id),
            },
        )
    except Exception as exc:
        log.exception("Linux lab provisioning failed")
        raise HTTPException(503, "Could not start the approved Linux image") from exc


def _matches(container, session: LabSession) -> bool:
    labels = container.labels or {}
    return all((
        labels.get("nexis.managed") == "true",
        labels.get("nexis.module") == "linux",
        labels.get("nexis.user_id") == str(session.user_id),
        labels.get("nexis.challenge_id") == str(session.challenge_id),
    ))


def fetch_container(client, session: LabSession):
    """Never accept a container id from the caller; use the DB's stored id."""
    try:
        container = client.containers.get(session.container_id)
    except Exception as exc:
        from docker.errors import NotFound
        if isinstance(exc, NotFound):
            raise HTTPException(410, "This Linux container no longer exists") from exc
        raise HTTPException(503, "Cannot retrieve Linux container") from exc
    if not _matches(container, session):
        raise HTTPException(403, "Docker container ownership labels do not match")
    try:
        container.reload()
        if container.attrs.get("State", {}).get("Running") is not True:
            raise HTTPException(410, "This Linux container is not running")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, "Cannot inspect Linux container state") from exc
    return container


def remove_container(client, session: LabSession) -> None:
    try:
        container = client.containers.get(session.container_id)
    except Exception as exc:
        from docker.errors import NotFound
        if isinstance(exc, NotFound):
            return  # Auto-removed / already gone.
        raise HTTPException(503, "Cannot retrieve Linux container for cleanup") from exc
    if not _matches(container, session):
        raise HTTPException(403, "Refusing to remove a container with mismatched labels")
    try:
        container.remove(force=True)
    except Exception as exc:
        from docker.errors import NotFound
        if not isinstance(exc, NotFound):
            log.exception("Linux session %s could not be cleaned up", session.id)
            raise HTTPException(503, "Linux container removal failed") from exc


def cleanup_expired(db, client):
    """Best-effort; retry failures on next cycle, do not mark a live container removed."""
    sessions = db.scalars(
        select(LabSession).join(Challenge, LabSession.challenge_id == Challenge.id)
        .where(Challenge.image_name.in_(LABS), LabSession.status == "running")
    ).all()
    changed = 0
    for session in sessions:
        if not expired(session):
            continue
        try:
            remove_container(client, session)
        except HTTPException:
            log.exception("Could not expire session %s", session.id)
            continue
        session.status = "expired"
        db.add(Event(user_id=session.user_id, challenge_id=session.challenge_id, kind="linux_lab_expired"))
        changed += 1
    if changed:
        db.commit()
    return changed


def snapshot(container, verifier: str = UNI02.verifier) -> dict:
    """Fixed argv, no client-supplied shell or Docker IDs. Limit JSON response size."""
    try:
        result = container.exec_run(
            # -I ignores PYTHON* variables, user site-packages and the working directory,
            # so no file the student writes can run inside the verifier.
            ["python3", "-I", "-B", verifier, "--snapshot-only"],
            user=VERIFIER, workdir="/", tty=False,
        )
        raw = result.output
        if result.exit_code != 0 or not isinstance(raw, bytes) or len(raw) > 16384:
            raise ValueError("Verifier failed or returned oversized output")
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
            raise ValueError("Invalid verifier response")
        return data
    except Exception as exc:
        log.warning("%s failed: %s", verifier, type(exc).__name__)
        raise HTTPException(503, "Linux verifier could not inspect this session") from exc


def _kill_quietly(container) -> None:
    try:
        container.kill()
    except Exception as exc:
        log.warning("Could not stop a container with a stuck script: %s", type(exc).__name__)


def run_script(container, case: dict) -> dict:
    """Run one of the student's scripts on test input and return what it printed.

    The result is the student's own output, so callers must judge it here on the host,
    against input the student could not know in advance.
    """
    # A script can freeze or flood its runner, which has the same uid. Ending the whole
    # container is the one stop it cannot prevent; an ordinary endless loop never gets here.
    watchdog = threading.Timer(SCRIPT_SECONDS, _kill_quietly, [container])
    watchdog.daemon = True
    watchdog.start()
    try:
        raw = b""
        for chunk in container.exec_run(
            ["python3", "-I", "-B", "/opt/nexis/run_script.py", json.dumps(case)],
            user=SCRIPT_RUNNER, workdir="/", tty=False, stream=True,
        ).output:
            raw += chunk
            if len(raw) > SCRIPT_OUTPUT_BYTES:
                raise ValueError("Runner returned oversized output")
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("output"), str):
            raise ValueError("Invalid runner response")
        return data
    except Exception as exc:
        log.warning("Script run failed: %s", type(exc).__name__)
        raise HTTPException(503, "Your script could not be run. Check it in the terminal and try again") from exc
    finally:
        watchdog.cancel()


def reap_once() -> None:
    if not settings.nexis_allow_docker:
        return
    with SessionLocal() as db:
        cleanup_expired(db, docker_client())


async def reaper_loop() -> None:
    while True:
        await asyncio.sleep(REAPER_SECONDS)
        try:
            await asyncio.to_thread(reap_once)
        except Exception:
            log.exception("Background Linux cleanup failed; will retry")

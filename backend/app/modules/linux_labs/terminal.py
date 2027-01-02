"""Authenticated browser terminal for the student's own Linux lab container.

Protocol (WebSocket):
  client -> server, JSON text: {"type": "auth", "token": "<JWT>"}   must be first
                               {"type": "input", "data": "ls\\n"}
                               {"type": "resize", "cols": 80, "rows": 24}
  server -> client, binary frames: raw terminal output

The token travels in the first message, not in the URL, so it never reaches access logs.
The client never chooses a container, user or command: the container id comes from the
database and the shell is fixed. Each session has one terminal; opening a new one (for
example after a page refresh) replaces the old one.
"""

import asyncio
import contextlib
import json
import logging
import threading

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.security import HTTPAuthorizationCredentials

from app.core.db import SessionLocal
from app.core.models import Challenge, LabSession
from app.core.security import current_user
from . import service

log = logging.getLogger("nexis.linux_labs.terminal")
router = APIRouter()

AUTH_SECONDS = 10
MAX_INPUT_CHARS = 65_536
READ_BYTES = 4096

# Application close codes, mirrored by the web page.
CLOSE_REJECTED = 4401
CLOSE_UNAVAILABLE = 4409
CLOSE_ENDED = 4000

SHELL = ["/bin/bash"]

# Closing an exec stream does not stop its process, so shells would pile up against
# pids_limit. This ends every process attached to a terminal (stat field tty_nr != 0);
# the container's main process and the verifier have none and are left alone.
END_SHELLS = ["/bin/bash", "-c", """
for dir in /proc/[0-9]*; do
  read -r stat < "$dir/stat" || continue
  set -- ${stat##*) }
  [ "$5" = 0 ] || kill -KILL "${dir#/proc/}"
done 2>/dev/null
exit 0
"""]


class _Slot:
    """Serialises open/close for one session and remembers which terminal is current."""

    def __init__(self):
        self.lock = asyncio.Lock()
        self.owner: object | None = None
        self.users = 0


_slots: dict[int, _Slot] = {}
_cleanups: set[asyncio.Task] = set()


def _authorize(token: str, session_id: int):
    """Return the caller's running container, or raise HTTPException."""
    with SessionLocal() as db:
        user = current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=token), db)
        session = db.get(LabSession, session_id)
        # Only the owner: an instructor may view or stop a lab but not type in it.
        if session is None or session.user_id != user.id:
            raise HTTPException(404, "Linux lab session not found")
        challenge = db.get(Challenge, session.challenge_id)
        if not challenge or challenge.image_name != service.IMAGE or challenge.category != "Linux":
            raise HTTPException(404, "Linux lab session not found")
        if session.status != "running" or service.expired(session):
            raise HTTPException(409, "This Linux lab is not running")
        client = service.docker_client()
        return client, service.fetch_container(client, session)


def _end_shells(container) -> None:
    try:
        container.exec_run(END_SHELLS, user=service.STUDENT, workdir="/")
    except Exception as exc:  # The container is usually already gone.
        log.debug("Terminal cleanup skipped: %s", type(exc).__name__)


def _open_shell(client, container):
    """Start the fixed shell; return (exec id, owning object, raw socket)."""
    _end_shells(container)
    exec_id = client.api.exec_create(
        container.id, SHELL, stdin=True, tty=True, user=service.STUDENT,
        workdir="/home/student", environment={"TERM": "xterm-256color"},
    )["Id"]
    stream = client.api.exec_start(exec_id, tty=True, socket=True)
    # Linux returns a SocketIO wrapper around the socket; Windows returns the pipe itself.
    sock = getattr(stream, "_sock", stream)
    sock.settimeout(None)  # An idle student must not hit the client's request timeout.
    return exec_id, stream, sock


class _Output:
    """Copies shell output to the browser from a blocking reader thread."""

    def __init__(self, sock, websocket: WebSocket, name: str):
        self.sock, self.websocket = sock, websocket
        self.loop = asyncio.get_running_loop()
        self.ended = asyncio.Event()
        self.stopped = False
        self.sending: asyncio.Task | None = None
        self.thread = threading.Thread(target=self._read, daemon=True, name=name)
        self.thread.start()

    def _read(self) -> None:
        buffer = bytearray(READ_BYTES)
        try:
            while count := self.sock.recv_into(buffer):
                # Waiting for each send keeps a flooding command from filling memory.
                asyncio.run_coroutine_threadsafe(
                    self._send(bytes(buffer[:count])), self.loop
                ).result()
        except Exception as exc:  # Closed by either side; Windows raises its own pipe errors.
            log.debug("Terminal output ended: %s", type(exc).__name__)
        finally:
            with contextlib.suppress(RuntimeError):  # Event loop already closed at shutdown.
                self.loop.call_soon_threadsafe(self.ended.set)

    async def _send(self, data: bytes) -> None:
        if self.stopped:
            raise ConnectionError("Browser has left")
        self.sending = asyncio.current_task()
        await self.websocket.send_bytes(data)

    async def stop(self) -> None:
        """Release the thread even if it is waiting on a browser that stopped reading."""
        self.stopped = True
        if self.sending:
            self.sending.cancel()
        await asyncio.to_thread(self.thread.join, 5)


def _parse(raw: str) -> dict:
    if len(raw) > MAX_INPUT_CHARS:
        raise ValueError("Message too large")
    message = json.loads(raw)
    if not isinstance(message, dict):
        raise ValueError("Message must be an object")
    return message


async def _pump_input(websocket: WebSocket, client, exec_id: str, sock) -> None:
    while True:
        message = _parse(await websocket.receive_text())
        if message.get("type") == "input" and isinstance(message.get("data"), str):
            await asyncio.to_thread(sock.sendall, message["data"].encode("utf-8", "replace"))
        elif message.get("type") == "resize":
            cols, rows = message.get("cols"), message.get("rows")
            if type(cols) is int and type(rows) is int and 0 < cols <= 500 and 0 < rows <= 500:
                try:
                    await asyncio.to_thread(client.api.exec_resize, exec_id, height=rows, width=cols)
                except Exception as exc:  # Cosmetic; the shell may have just ended.
                    log.debug("Terminal resize failed: %s", type(exc).__name__)


async def _close(websocket: WebSocket, code: int, reason: str) -> None:
    with contextlib.suppress(Exception):  # The browser may already have left.
        await websocket.close(code, reason)


async def _clean_up(session_id: int, slot: _Slot, me: object, container, stream, output) -> None:
    async with slot.lock:
        # A newer terminal already ended our shell; do not touch its processes.
        if slot.owner is me:
            slot.owner = None
            await asyncio.to_thread(_end_shells, container)
    slot.users -= 1
    if slot.users == 0:
        _slots.pop(session_id, None)
    if stream is not None:
        if output is not None:  # Ending the shell ends the stream, so this is brief.
            await output.stop()
        with contextlib.suppress(Exception):
            # Docker's SDK keeps the HTTP response on the stream; closing it closes both.
            getattr(stream, "_response", stream).close()


@router.websocket("/{session_id}/terminal")
async def terminal(websocket: WebSocket, session_id: int):
    await websocket.accept()
    try:
        first = _parse(await asyncio.wait_for(websocket.receive_text(), AUTH_SECONDS))
        if first.get("type") != "auth" or not isinstance(first.get("token"), str):
            raise ValueError("Expected an auth message")
        client, container = await asyncio.to_thread(_authorize, first["token"], session_id)
    except WebSocketDisconnect:
        return
    except HTTPException as exc:
        code = CLOSE_REJECTED if exc.status_code in (401, 403, 404) else CLOSE_UNAVAILABLE
        return await _close(websocket, code, str(exc.detail))
    except (ValueError, KeyError, asyncio.TimeoutError):
        return await _close(websocket, CLOSE_REJECTED, "Login required")

    me = object()
    slot = _slots.setdefault(session_id, _Slot())
    slot.users += 1
    stream = output = None
    tasks: list[asyncio.Task] = []
    try:
        async with slot.lock:
            slot.owner = me
            exec_id, stream, sock = await asyncio.to_thread(_open_shell, client, container)
        output = _Output(sock, websocket, f"linux-terminal-{session_id}")
        tasks = [asyncio.create_task(_pump_input(websocket, client, exec_id, sock)),
                 asyncio.create_task(output.ended.wait())]
        finished, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in finished:
            task.result()
        await _close(websocket, CLOSE_ENDED, "Terminal session ended")
    except WebSocketDisconnect:
        pass
    except ValueError:
        await _close(websocket, CLOSE_REJECTED, "Invalid terminal message")
    except Exception as exc:
        log.warning("Linux terminal %s failed: %s", session_id, type(exc).__name__)
        await _close(websocket, CLOSE_UNAVAILABLE, "The terminal is unavailable")
    finally:
        for task in tasks:
            task.cancel()
        # Kept as its own task: a cancelled request must still not leave a shell behind.
        cleanup = asyncio.create_task(_clean_up(session_id, slot, me, container, stream, output))
        _cleanups.add(cleanup)
        cleanup.add_done_callback(_cleanups.discard)
        await asyncio.shield(cleanup)

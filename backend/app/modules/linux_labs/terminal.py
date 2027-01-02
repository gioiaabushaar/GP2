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
import queue
import socket
import threading
import time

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
MAX_PENDING_INPUTS = 16  # Unread messages allowed while the shell is not reading.
END_SHELLS_SECONDS = 3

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
        self.owner: _Terminal | None = None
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


def _end_shells(client, container) -> bool:
    """Return True once every earlier shell is gone.

    Polled with a deadline instead of waiting on the exec stream: this runs as the
    student, whose processes could freeze it and hold a server thread forever.
    """
    try:
        exec_id = client.api.exec_create(
            container.id, END_SHELLS, user=service.STUDENT, workdir="/")["Id"]
        client.api.exec_start(exec_id, detach=True)
        deadline = time.monotonic() + END_SHELLS_SECONDS
        while time.monotonic() < deadline:
            state = client.api.exec_inspect(exec_id)
            if not state["Running"]:
                return state["ExitCode"] == 0
            time.sleep(0.02)
    except Exception as exc:  # The container is usually already gone.
        log.debug("Terminal cleanup skipped: %s", type(exc).__name__)
    return False


def _open_shell(client, container):
    """Start the fixed shell; return (exec id, stream that owns the socket)."""
    exec_id = client.api.exec_create(
        container.id, SHELL, stdin=True, tty=True, user=service.STUDENT,
        workdir="/home/student", environment={"TERM": "xterm-256color"},
    )["Id"]
    stream = client.api.exec_start(exec_id, tty=True, socket=True)
    return exec_id, stream


class _Terminal:
    """One browser connected to one shell.

    Docker's socket is blocking and the student decides when the shell reads or writes, so
    both directions get their own thread. Nothing here may block the shared thread pool,
    and close() always releases both threads, whatever is running in the container.
    """

    def __init__(self, stream, websocket: WebSocket, name: str):
        self.stream, self.websocket = stream, websocket
        # Linux returns a SocketIO wrapper around the socket; Windows the pipe itself.
        self.sock = getattr(stream, "_sock", stream)
        self.sock.settimeout(None)  # An idle student must not hit the client's timeout.
        self.loop = asyncio.get_running_loop()
        self.ended = asyncio.Event()
        self.inputs: queue.Queue[bytes] = queue.Queue(MAX_PENDING_INPUTS)
        self.sending: asyncio.Task | None = None
        for target in (self._read, self._write):
            threading.Thread(target=target, daemon=True, name=name).start()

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
            self._shutdown()  # Before closing: close() alone does not wake a blocked writer.
            with contextlib.suppress(Exception):
                # Docker's SDK keeps the HTTP response on the stream; closing it closes both.
                getattr(self.stream, "_response", self.stream).close()

    def _write(self) -> None:
        try:
            while data := self.inputs.get():
                self.sock.sendall(data)
        except Exception as exc:
            log.debug("Terminal input ended: %s", type(exc).__name__)

    async def _send(self, data: bytes) -> None:
        if self.ended.is_set():
            raise ConnectionError("Terminal closed")
        self.sending = asyncio.current_task()
        await self.websocket.send_bytes(data)

    def _shutdown(self) -> None:
        with contextlib.suppress(Exception):  # Already closed.
            self.sock.shutdown(socket.SHUT_RDWR)

    def write(self, data: bytes) -> None:
        if data:  # Empty bytes mean "stop" to the writer thread.
            self.inputs.put_nowait(data)

    def close(self) -> None:
        self.ended.set()
        if self.sending:
            self.sending.cancel()
        self._shutdown()
        with contextlib.suppress(queue.Full):  # Full: the shutdown above ends the writer.
            self.inputs.put_nowait(b"")


def _parse(raw: str) -> dict:
    if len(raw) > MAX_INPUT_CHARS:
        raise ValueError("Message too large")
    message = json.loads(raw)
    if not isinstance(message, dict):
        raise ValueError("Message must be an object")
    return message


async def _pump_input(websocket: WebSocket, client, exec_id: str, shell: _Terminal) -> None:
    while True:
        message = _parse(await websocket.receive_text())
        if message.get("type") == "input" and isinstance(message.get("data"), str):
            shell.write(message["data"].encode("utf-8", "replace"))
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


async def _clean_up(session_id: int, slot: _Slot, shell, client, container) -> None:
    async with slot.lock:
        # A newer terminal already ended our shell; do not touch its processes.
        if shell is not None and slot.owner is shell:
            slot.owner = None
            await asyncio.to_thread(_end_shells, client, container)
    if shell is not None:
        shell.close()
    slot.users -= 1
    if slot.users == 0:
        _slots.pop(session_id, None)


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

    slot = _slots.setdefault(session_id, _Slot())
    slot.users += 1
    shell: _Terminal | None = None
    tasks: list[asyncio.Task] = []
    try:
        async with slot.lock:
            clean = await asyncio.to_thread(_end_shells, client, container)
            if slot.owner is not None:  # Closed here even if its processes refused to end.
                slot.owner.close()
                slot.owner = None
            if not clean:
                raise RuntimeError("Earlier shells could not be ended")
            exec_id, stream = await asyncio.to_thread(_open_shell, client, container)
            shell = slot.owner = _Terminal(stream, websocket, f"linux-terminal-{session_id}")
        tasks = [asyncio.create_task(_pump_input(websocket, client, exec_id, shell)),
                 asyncio.create_task(shell.ended.wait())]
        finished, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in finished:
            task.result()
        await _close(websocket, CLOSE_ENDED, "Terminal session ended")
    except WebSocketDisconnect:
        pass
    except ValueError:
        await _close(websocket, CLOSE_REJECTED, "Invalid terminal message")
    except queue.Full:
        await _close(websocket, CLOSE_UNAVAILABLE, "The running program is not reading input")
    except Exception as exc:
        log.warning("Linux terminal %s failed: %s", session_id, type(exc).__name__)
        await _close(websocket, CLOSE_UNAVAILABLE, "The terminal is unavailable")
    finally:
        for task in tasks:
            task.cancel()
        # Kept as its own task: a cancelled request must still not leave a shell behind.
        cleanup = asyncio.create_task(_clean_up(session_id, slot, shell, client, container))
        _cleanups.add(cleanup)
        cleanup.add_done_callback(_cleanups.discard)
        await asyncio.shield(cleanup)

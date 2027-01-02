"""Linux lab API, start guard, isolation options and browser terminal, without a Docker Engine.

The last test runs the same flow on a real engine; enable it with NEXIS_TEST_REAL_DOCKER=1
after building nexis-linux-uni02:v0.1.
"""
import importlib.util
import os
import queue
import stat
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

os.environ["NEXIS_DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.gettempdir(), "nexis_pytest_linux_labs.db").replace("\\", "/")
os.environ["NEXIS_SECRET_KEY"] = "pytest-only-secret-key-for-linux-lab-tests"
os.environ["NEXIS_ALLOW_DOCKER"] = "false"

import pytest
from docker.errors import NotFound
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import settings
from app.core.db import Base, SessionLocal, engine
from app.core.models import Challenge, LabSession
from app.main import app
from app.modules.labs import router as labs_router, slots
from app.modules.linux_labs import service, terminal

PASSWORD = "SecurePassword123!"


class FakeShell:
    """Echoes input back, like a terminal; ends when its container's shells are killed."""

    def __init__(self):
        self.output = queue.Queue()
        self.timeout = "unset"
        self.stuck = False  # True: a program that never reads its input.
        self.writing = threading.Event()
        self.released = threading.Event()
        self.closed = False

    def settimeout(self, value):
        self.timeout = value

    def sendall(self, data):
        if self.stuck:
            self.writing.set()
            self.released.wait(30)
            raise OSError("closed")
        self.output.put(data)

    def recv_into(self, buffer):
        data = self.output.get(timeout=10)
        buffer[:len(data)] = data
        return len(data)

    def shutdown(self, how):
        if self.closed:
            raise OSError("closed")
        self.released.set()
        self.output.put(b"")

    def close(self):
        self.closed = True  # Like a real socket, this does not wake a blocked sendall.


class FakeContainer:
    def __init__(self, client, cid, options):
        self.client, self.id, self.options = client, cid, options
        self.labels = options.get("labels", {})
        self.attrs = {"State": {"Running": True}}
        self.execs, self.shells = [], []

    def reload(self):
        pass

    def remove(self, force=False):
        self.client.alive.pop(self.id, None)
        self._end_shells()

    def _end_shells(self):
        for shell in self.shells:
            shell.output.put(b"")
        self.shells = []

    def exec_run(self, command, **options):
        self.execs.append((command, options))


class FakeDocker:
    def __init__(self):
        self.alive, self.n, self.resizes = {}, 0, []
        self.containers = self.api = self
        self.gate = None  # Set to a Barrier/Event to hold container creation open.
        self.entered = threading.Event()
        self.frozen = False  # True: the student suspended the cleanup process.

    def run(self, image, **options):
        self.entered.set()
        if self.gate:
            self.gate.wait(10)
        self.n += 1
        container = FakeContainer(self, f"fake{self.n:060d}", options)
        self.alive[container.id] = container
        return container

    def get(self, cid):
        if cid not in self.alive:
            raise NotFound("gone")
        return self.alive[cid]

    def exec_create(self, cid, command, **options):
        self.alive[cid].execs.append((command, options))
        return {"Id": cid}

    def exec_inspect(self, exec_id):
        return {"Running": self.frozen, "ExitCode": None if self.frozen else 0}

    def exec_start(self, exec_id, detach=False, **options):
        if detach:  # END_SHELLS
            if not self.frozen:
                self.alive[exec_id]._end_shells()
            return None
        shell = FakeShell()
        self.alive[exec_id].shells.append(shell)
        return shell

    def exec_resize(self, exec_id, height, width):
        self.resizes.append((width, height))


def _login(client, email):
    client.post("/api/auth/register", json={"email": email, "full_name": "Test Student", "password": PASSWORD})
    token = client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).json()["access_token"]
    return {"Authorization": "Bearer " + token}


@pytest.fixture()
def env(monkeypatch):
    fake = FakeDocker()
    monkeypatch.setattr(service, "docker_client", lambda: fake)
    monkeypatch.setattr(labs_router, "client_or_503", lambda: fake)
    monkeypatch.setattr(settings, "nexis_allow_docker", True)
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as client:
        headers = _login(client, "s@example.com")
        with SessionLocal() as db:
            db.add(Challenge(title="UNI-02", description="Linux", category="Linux", difficulty="Easy",
                             points=100, flag_hash="x", image_name=service.IMAGE))
            db.add(Challenge(title="Demo", description="Demo", category="Web", difficulty="Easy",
                             points=100, flag_hash="x", image_name="nexis-demo-lab:latest"))
            db.commit()
        yield client, headers, fake


LINUX, GENERAL = "/api/linux-labs/start/1", "/api/labs/start/2"


# ---------- start guard ----------

@pytest.mark.parametrize("second", [LINUX, GENERAL])
def test_two_simultaneous_starts_create_one_container(env, second):
    client, h, fake = env
    fake.gate = threading.Event()
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(client.post, LINUX, headers=h)
        assert fake.entered.wait(10)  # The first request is now inside Docker.
        assert client.post(second, headers=h).status_code == 409
        fake.gate.set()
        assert first.result().status_code == 201
    assert len(fake.alive) == 1


def test_another_student_is_not_blocked_by_a_start_in_progress(env):
    client, h, fake = env
    other = _login(client, "other@example.com")
    fake.gate = threading.Barrier(2)  # Passes only if both are creating at the same time.
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda head: client.post(LINUX, headers=head).status_code, (h, other)))
    assert results == [201, 201]


def test_host_capacity_limits_running_labs(env, monkeypatch):
    client, h, fake = env
    monkeypatch.setattr(slots, "max_labs", lambda: 1)
    assert client.post(GENERAL, headers=h).status_code == 201
    other = _login(client, "other@example.com")
    assert client.post(LINUX, headers=other).status_code == 503
    assert len(fake.alive) == 1


def test_failed_start_releases_the_slot(env, monkeypatch):
    client, h, fake = env
    with monkeypatch.context() as patch:
        patch.setattr(fake, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("docker error")))
        assert client.post(LINUX, headers=h).status_code == 503
    assert client.post(LINUX, headers=h).status_code == 201


# ---------- isolation ----------

@pytest.mark.parametrize("path, memory", [(LINUX, "256m"), (GENERAL, "128m")])
def test_containers_start_with_every_isolation_option(env, path, memory):
    client, h, fake = env
    assert client.post(path, headers=h).status_code == 201
    options = next(iter(fake.alive.values())).options
    assert options["network_disabled"] is True and options["read_only"] is True
    assert options["cap_drop"] == ["ALL"]
    assert options["security_opt"] == ["no-new-privileges:true"]
    assert options["user"] == "10001:10001"
    assert options["pids_limit"] == 64 and options["nano_cpus"] == 500_000_000
    assert options["mem_limit"] == options["memswap_limit"] == memory


def test_verifier_runs_isolated_from_the_student(env):
    container = FakeContainer(None, "x", {})
    with pytest.raises(Exception):
        service.snapshot(container)  # The fake returns no snapshot; only the call matters.
    command, options = container.execs[0]
    assert command[:2] == ["python3", "-I"]
    assert options["user"].split(":")[0] != service.STUDENT.split(":")[0]


# ---------- resuming ----------

def test_active_lab_can_be_found_again_after_closing_the_tab(env):
    client, h, fake = env
    assert client.get("/api/linux-labs/active", headers=h).json() is None
    started = client.post(LINUX, headers=h).json()
    assert client.get("/api/linux-labs/active", headers=h).json() == {
        "session_id": started["session_id"], "challenge_id": 1, "expires_at": started["expires_at"]}
    other = _login(client, "other@example.com")
    assert client.get("/api/linux-labs/active", headers=other).json() is None
    client.delete(f"/api/linux-labs/{started['session_id']}", headers=h)
    assert client.get("/api/linux-labs/active", headers=h).json() is None


# ---------- terminal ----------

def _terminal(client, session_id):
    return client.websocket_connect(f"/api/linux-labs/{session_id}/terminal")


def _auth(ws, headers):
    ws.send_json({"type": "auth", "token": headers["Authorization"].removeprefix("Bearer ")})


def _close_code(ws):
    with pytest.raises(WebSocketDisconnect) as closed:
        while True:
            ws.receive_bytes()
    return closed.value.code


def test_terminal_relays_input_output_and_size(env):
    client, h, fake = env
    sid = client.post(LINUX, headers=h).json()["session_id"]
    container = next(iter(fake.alive.values()))
    with _terminal(client, sid) as ws:
        _auth(ws, h)
        ws.send_json({"type": "resize", "cols": 100, "rows": 30})
        ws.send_json({"type": "resize", "cols": 100000, "rows": -1})  # Ignored.
        ws.send_json({"type": "input", "data": "ls\n"})
        assert ws.receive_bytes() == b"ls\n"
        assert fake.resizes == [(100, 30)]
        assert container.shells[0].timeout is None
    command, options = next(e for e in container.execs if e[0] == terminal.SHELL)
    assert options["user"] == service.STUDENT
    deadline = time.monotonic() + 5
    while container.shells and time.monotonic() < deadline:
        time.sleep(0.01)
    assert container.shells == []  # No shell is left behind.


def test_terminal_rejects_everyone_but_the_owner(env):
    client, h, fake = env
    sid = client.post(LINUX, headers=h).json()["session_id"]
    container = next(iter(fake.alive.values()))
    other = _login(client, "other@example.com")
    for message in ({"type": "auth", "token": "bad"}, {"type": "input", "data": "id\n"},
                    {"type": "auth", "token": other["Authorization"].removeprefix("Bearer ")}, [1]):
        with _terminal(client, sid) as ws:
            ws.send_json(message)
            assert _close_code(ws) == terminal.CLOSE_REJECTED
    assert container.execs == []


def test_terminal_refuses_a_lab_that_expired(env):
    client, h, fake = env
    sid = client.post(LINUX, headers=h).json()["session_id"]
    with SessionLocal() as db:
        db.get(LabSession, sid).started_at -= timedelta(minutes=service.TTL_MINUTES + 1)
        db.commit()
    with _terminal(client, sid) as ws:
        _auth(ws, h)
        assert _close_code(ws) == terminal.CLOSE_UNAVAILABLE


def test_stopping_the_lab_closes_its_terminal(env):
    client, h, fake = env
    sid = client.post(LINUX, headers=h).json()["session_id"]
    with _terminal(client, sid) as ws:
        _auth(ws, h)
        ws.send_json({"type": "input", "data": "x"})
        ws.receive_bytes()
        client.delete(f"/api/linux-labs/{sid}", headers=h)
        assert _close_code(ws) == terminal.CLOSE_ENDED


def test_a_new_terminal_replaces_the_old_one(env):
    client, h, fake = env
    sid = client.post(LINUX, headers=h).json()["session_id"]
    with _terminal(client, sid) as old:
        _auth(old, h)
        old.send_json({"type": "input", "data": "x"})
        old.receive_bytes()
        with _terminal(client, sid) as new:
            _auth(new, h)
            assert _close_code(old) == terminal.CLOSE_ENDED
            new.send_json({"type": "input", "data": "still alive"})
            assert new.receive_bytes() == b"still alive"


def _terminal_threads():
    return sum(t.name.startswith("linux-terminal-") for t in threading.enumerate())


def _wait_until(condition):
    deadline = time.monotonic() + 5
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return condition()


def test_program_that_never_reads_cannot_hold_server_threads(env):
    client, h, fake = env
    sid = client.post(LINUX, headers=h).json()["session_id"]
    container = next(iter(fake.alive.values()))
    for _ in range(3):
        with _terminal(client, sid) as ws:
            _auth(ws, h)
            assert _wait_until(lambda: container.shells)
            container.shells[0].stuck = True
            for _ in range(terminal.MAX_PENDING_INPUTS + 5):
                ws.send_json({"type": "input", "data": "x"})
            assert _close_code(ws) == terminal.CLOSE_UNAVAILABLE
    assert _wait_until(lambda: _terminal_threads() == 0)


def test_shell_ending_during_a_blocked_write_releases_both_threads(env):
    client, h, fake = env
    sid = client.post(LINUX, headers=h).json()["session_id"]
    container = next(iter(fake.alive.values()))
    with _terminal(client, sid) as ws:
        _auth(ws, h)
        assert _wait_until(lambda: container.shells)
        shell = container.shells[0]
        shell.stuck = True
        ws.send_json({"type": "input", "data": "x"})
        assert shell.writing.wait(5)
        shell.output.put(b"")  # The shell exits on its own.
        assert _close_code(ws) == terminal.CLOSE_ENDED
    assert _wait_until(lambda: _terminal_threads() == 0)


def test_frozen_cleanup_cannot_keep_old_terminals_open(env, monkeypatch):
    client, h, fake = env
    monkeypatch.setattr(terminal, "END_SHELLS_SECONDS", 0.1)
    sid = client.post(LINUX, headers=h).json()["session_id"]
    container = next(iter(fake.alive.values()))
    with _terminal(client, sid) as old:
        _auth(old, h)
        assert _wait_until(lambda: container.shells)
        fake.frozen = True
        with _terminal(client, sid) as new:
            _auth(new, h)
            assert _close_code(new) == terminal.CLOSE_UNAVAILABLE
        assert _close_code(old) == terminal.CLOSE_ENDED
    assert _wait_until(lambda: _terminal_threads() == 0)


@pytest.mark.skipif(os.name == "nt", reason="FIFOs are a Linux feature")
def test_verifier_does_not_wait_on_a_file_swapped_for_a_fifo(tmp_path, monkeypatch):
    path = Path(__file__).parents[2] / "docker/linux/uni-02-basic-linux/lab2_verifier.py"
    spec = importlib.util.spec_from_file_location("lab2_verifier", path)
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    lab = tmp_path / "Assignment 2" / "Lab2"
    lab.mkdir(parents=True)
    os.mkfifo(lab / "me.txt")
    real, answers = stat.S_ISREG, iter([True])  # lstat still saw the regular file.
    monkeypatch.setattr(verifier.stat, "S_ISREG", lambda mode: next(answers, None) or real(mode))
    results = queue.Queue()
    threading.Thread(target=lambda: results.put(verifier.collect_snapshot(tmp_path)), daemon=True).start()
    snapshot = results.get(timeout=5)
    assert snapshot["files"]["me.txt"]["exists"] is False and snapshot["invalid_paths"]


# ---------- real Docker Engine (opt in) ----------

@pytest.mark.skipif(os.getenv("NEXIS_TEST_REAL_DOCKER") != "1", reason="needs Docker and the UNI-02 image")
def test_real_container_solve_and_forgery(monkeypatch):
    monkeypatch.setattr(settings, "nexis_allow_docker", True)
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as client:
        h = _login(client, "s@example.com")
        with SessionLocal() as db:
            db.add(Challenge(title="UNI-02", description="Linux", category="Linux", difficulty="Easy",
                             points=100, flag_hash="x", image_name=service.IMAGE))
            db.commit()
        sid = client.post(LINUX, headers=h).json()["session_id"]
        docker_client = service.docker_client()
        with SessionLocal() as db:
            container = docker_client.containers.get(db.get(LabSession, sid).container_id)

        def check(stage):
            return client.post(f"/api/linux-labs/{sid}/check/{stage}", headers=h).json()

        def ttys():
            out = container.exec_run(["/bin/bash", "-c", "for d in /proc/[0-9]*; do read -r s < $d/stat; set -- ${s##*) }; echo $5; done"])
            return sum(line not in (b"0", b"") for line in out.output.split(b"\n"))

        def run(ws, command):
            ws.send_json({"type": "input", "data": command + "; echo do''ne\n"})
            seen = b""
            while b"done" not in seen:
                seen += ws.receive_bytes()
            return seen

        try:
            host = container.attrs["HostConfig"]
            assert host["Memory"] == host["MemorySwap"] == 256 * 1024 * 1024
            with _terminal(client, sid) as ws:
                _auth(ws, h)
                assert b"uid=10001(student)" in run(ws, "id")
                # Code the student plants must not run inside the verifier.
                run(ws, "d=$(python3 -c 'import site; print(site.getusersitepackages())'); mkdir -p $d; "
                        "echo 'print(\"{}\"); raise SystemExit' > $d/usercustomize.py; cp $d/usercustomize.py ~/json.py")
                assert check("E2")["pass"] is False
                run(ws, "sleep 300 & true")
                run(ws, "mkdir -p 'Assignment 2/Lab2' && cd 'Assignment 2/Lab2' && echo me > me.txt")
                assert check("E2")["pass"] is True
            with _terminal(client, sid) as ws:  # Reconnecting keeps the files.
                _auth(ws, h)
                run(ws, "cd 'Assignment 2/Lab2' && cp me.txt mycopy.txt")
                assert ttys() == 1
                assert check("E3")["pass"] is True
                run(ws, "mv mycopy.txt newcopy.txt")
                assert check("E4")["pass"] is True
                run(ws, "rm me.txt")
                assert check("E5")["pass"] is True
                run(ws, "cd ~ && rm -r 'Assignment 2/Lab2'")
                assert check("E6") == {"stage": "E6", "pass": True, "already_passed": False, "points_new": 20,
                                       "note": "Lab2 is absent (does not prove which command was used)",
                                       "cleanup_pending": False}
                assert _close_code(ws) == terminal.CLOSE_ENDED
        finally:
            try:
                container.remove(force=True)
            except Exception:
                pass

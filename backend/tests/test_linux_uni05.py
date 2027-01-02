"""UNI-05 (CY371 Lab 5): verifier, grader, API and lab registry.

The tests marked `real` need a Docker engine; enable them with NEXIS_TEST_REAL_DOCKER=1
after building nexis-linux-uni05:v0.1 (the command is in its Dockerfile). Solving the lab also
needs the solutions, which are not published: set NEXIS_LINUX_SOLUTIONS to that JSON file.
"""
import gzip
import importlib.util
import io
import json
import os
import sys
import tarfile
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from test_linux_labs import _auth, _close_code, _login, _terminal, env  # noqa: F401  (env is a fixture)

from app.core.config import settings
from app.core.db import Base, SessionLocal, engine
from app.core.models import Challenge, LabSession, LinuxCheckpoint
from app.main import app
from app.modules.linux_labs import labs, seed, service, terminal
from app.modules.linux_labs.uni05 import STAGES, evaluate

LINUX_IMAGES = Path(__file__).parents[2] / "docker/linux"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


inspect_lib = _load("safe_inspect", LINUX_IMAGES / "_shared/safe_inspect.py")
verifier = _load("lab5_verifier", LINUX_IMAGES / "uni-05-file-system/lab5_verifier.py")


class Student:
    """Does the lab's steps in a temporary home and keeps the accepted checkpoints."""

    def __init__(self, home):
        self.home, self.lab, self.passed = home, home / "Documents/lab5", {}
        (home / "Documents").mkdir()

    def check(self, stage):
        ok, note, digest = evaluate(stage, verifier.collect_snapshot(self.home), self.passed)
        if ok:
            self.passed[stage] = {"pass": True, "me_sha256": digest}
        return ok

    def do(self, stage):
        lab = self.lab
        if stage == "E1":
            (lab / "section1").mkdir(parents=True)
            (lab / "section2").mkdir()
        elif stage == "E2":
            (lab / "section1/student-list").write_text("Walaa\nBana\nJiana\n")
        elif stage == "E3":
            (lab / "section2/student-list").write_bytes((lab / "section1/student-list").read_bytes())
        elif stage == "E4":
            (lab / "section1/student-list").rename(lab / "new.file")
        elif stage == "E5":
            (lab / "new.file1").write_text("Test Student 22\n")
        elif stage == "E6":
            self.archive("new.file", "new.file1")
        elif stage == "E7":
            (lab / "new.file.gz").write_bytes(gzip.compress((lab / "new.file").read_bytes()))
            (lab / "new.file").unlink()
        elif stage == "E8":
            (lab / "new.file").write_bytes(gzip.decompress((lab / "new.file.gz").read_bytes()))
            (lab / "new.file.gz").unlink()

    def archive(self, *names, mode="w"):
        with tarfile.open(self.lab / "my-archive.tar", mode) as archive:
            for name in names:
                archive.add(self.lab / name, arcname=name)

    def reach(self, stage):
        """Complete every checkpoint before `stage`."""
        for earlier in STAGES[:STAGES.index(stage)]:
            self.do(earlier)
            assert self.check(earlier), earlier
        return self


@pytest.fixture()
def student(tmp_path):
    return Student(tmp_path)


def test_each_step_passes_only_after_it_is_done(student):
    for stage in STAGES:
        assert not student.check(stage), stage
        student.do(stage)
        assert student.check(stage), stage


def test_checkpoints_cannot_be_skipped(student):
    for stage in STAGES:
        student.do(stage)
    assert student.check("E1")
    assert not any(student.check(stage) for stage in STAGES[1:])


def test_student_list_needs_all_three_names(student):
    student.reach("E2")
    (student.lab / "section1/student-list").write_text("Walaa Bana\n")
    assert not student.check("E2")


def test_copy_is_not_a_move_and_move_is_not_a_copy(student):
    student.reach("E3").do("E3")
    (student.lab / "section1/student-list").unlink()
    assert not student.check("E3")
    student.do("E2")
    assert student.check("E3")
    (student.lab / "new.file").write_bytes((student.lab / "section1/student-list").read_bytes())
    assert not student.check("E4")


@pytest.mark.parametrize("names, mode", [
    (["new.file"], "w"), (["new.file", "new.file1", "section2"], "w"), (["new.file", "new.file1"], "w:gz")])
def test_archive_must_hold_exactly_both_files(student, names, mode):
    student.reach("E6").archive(*names, mode=mode)
    assert not student.check("E6")


def test_archive_made_from_another_directory_is_accepted(student):
    student.reach("E6")
    with tarfile.open(student.lab / "my-archive.tar", "w") as archive:
        for name in ("new.file", "new.file1"):
            archive.add(student.lab / name, arcname="lab5/" + name)
    assert student.check("E6")


def test_compressed_file_must_hold_the_original_content(student):
    student.reach("E7").do("E7")
    (student.lab / "new.file.gz").write_bytes(gzip.compress(b"something else"))
    assert not student.check("E7")


def test_hostile_archives_stay_bounded():
    bomb = gzip.compress(bytes(20_000_000))
    assert inspect_lib.gunzip(bomb) is None
    assert inspect_lib.gunzip(b"\x1f\x8b broken") is None
    assert inspect_lib.tar_members(b"not a tar") is None
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        for number in range(inspect_lib.MAX_ARCHIVE_MEMBERS + 1):
            archive.addfile(tarfile.TarInfo(str(number)))
    assert inspect_lib.tar_members(stream.getvalue()) is None


def test_oversized_file_and_snapshot_without_content(student):
    student.reach("E5")
    (student.lab / "new.file1").write_bytes(b"x" * (inspect_lib.MAX_READ_BYTES + 1))
    assert not student.check("E5")
    (student.lab / "new.file1").write_text("PRIVATE-NAME 22")
    assert "PRIVATE-NAME" not in str(verifier.collect_snapshot(student.home))


@pytest.mark.skipif(os.name == "nt", reason="needs Linux symlinks and FIFOs")
def test_links_and_fifos_are_refused(student):
    student.reach("E2")
    target = student.lab / "section1/student-list"
    (student.home / "elsewhere").write_text("Walaa Bana Jiana")
    target.symlink_to(student.home / "elsewhere")
    assert not student.check("E2")
    target.unlink()
    os.mkfifo(target)
    assert not student.check("E2")


# ---------- registry, seed and API ----------

def test_every_lab_fits_the_database_and_totals_100_points():
    for lab in labs.LABS.values():
        assert all(len(stage) == 2 for stage in lab.stages) and len(set(lab.stages)) == len(lab.stages)
        assert lab.points(lab.stages) == 100
    assert tuple(labs.UNI05.stages) == STAGES


def _add_uni05():
    with SessionLocal() as db:
        lab = labs.UNI05
        challenge = Challenge(title=lab.title, description=lab.description, category="Linux", difficulty="Easy",
                              points=100, flag_hash="x", image_name=lab.image)
        db.add(challenge)
        db.commit()
        return challenge.id


def test_api_runs_the_lab_that_was_chosen(env, monkeypatch, tmp_path):  # noqa: F811
    client, h, fake = env
    cid = _add_uni05()
    catalog = {item["id"]: item for item in client.get("/api/linux-labs/catalog", headers=h).json()}
    assert catalog[1]["stages"] == ["E2", "E3", "E4", "E5", "E6"]
    assert list(catalog[cid]["tasks"]) == catalog[cid]["stages"] == list(STAGES)

    images = []
    create = fake.run
    monkeypatch.setattr(fake, "run", lambda image, **options: images.append(image) or create(image, **options))
    sid = client.post(f"/api/linux-labs/start/{cid}", headers=h).json()["session_id"]
    assert images == [labs.UNI05.image]
    assert client.get("/api/linux-labs/active", headers=h).json()["challenge_id"] == cid
    assert client.post(f"/api/linux-labs/{sid}/check/E9", headers=h).status_code == 422

    student = Student(tmp_path)
    used = []
    monkeypatch.setattr(service, "snapshot", lambda container, path: used.append(path) or verifier.collect_snapshot(student.home))
    points = 0
    for stage in STAGES:
        student.do(stage)
        result = client.post(f"/api/linux-labs/{sid}/check/{stage}", headers=h).json()
        assert result["pass"] is True, result
        points += result["points_new"]
    assert points == 100 and set(used) == {labs.UNI05.verifier}
    progress = client.get(f"/api/linux-labs/{sid}/progress", headers=h).json()
    assert progress["status"] == "completed" and progress["points_proposed"] == progress["possible_points"] == 100
    assert fake.alive == {}


def test_a_lab_rejects_checkpoints_of_another_lab(env):  # noqa: F811
    client, h, _ = env
    sid = client.post("/api/linux-labs/start/1", headers=h).json()["session_id"]
    assert client.post(f"/api/linux-labs/{sid}/check/E8", headers=h).status_code == 422
    with SessionLocal() as db:
        assert db.query(LinuxCheckpoint).count() == 0


def test_seed_registers_each_lab_once():
    Base.metadata.drop_all(bind=engine)
    seed.main()
    seed.main()
    with SessionLocal() as db:
        assert sorted(c.image_name for c in db.query(Challenge)) == sorted(labs.LABS)


# ---------- real Docker Engine (opt in) ----------

real = pytest.mark.skipif(os.getenv("NEXIS_TEST_REAL_DOCKER") != "1", reason="needs Docker and the lab image")


def solutions(code):
    """The unpublished solution of one lab; skips the test when it is not available."""
    path = os.getenv("NEXIS_LINUX_SOLUTIONS")
    if not path:
        pytest.skip("needs the unpublished solutions: set NEXIS_LINUX_SOLUTIONS to their JSON file")
    return json.loads(Path(path).read_text(encoding="utf-8"))[code]


@contextmanager
def real_lab(monkeypatch, lab):
    """Start a lab through the API; yield (container, check(stage), run(command), closed())."""
    monkeypatch.setattr(settings, "nexis_allow_docker", True)
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as client:
        h = _login(client, "s@example.com")
        with SessionLocal() as db:
            challenge = Challenge(title=lab.title, description=lab.description, category="Linux", difficulty="Easy",
                                  points=100, flag_hash="x", image_name=lab.image)
            db.add(challenge)
            db.commit()
            cid = challenge.id
        sid = client.post(f"/api/linux-labs/start/{cid}", headers=h).json()["session_id"]
        with SessionLocal() as db:
            container = service.docker_client().containers.get(db.get(LabSession, sid).container_id)
        try:
            with _terminal(client, sid) as ws:
                _auth(ws, h)

                def check(stage):
                    return client.post(f"/api/linux-labs/{sid}/check/{stage}", headers=h).json()

                def run(command):
                    ws.send_json({"type": "input", "data": command + "; echo do''ne\n"})
                    seen = b""
                    while b"done" not in seen:
                        seen += ws.receive_bytes()
                    return seen

                yield container, check, run, lambda: _close_code(ws) == terminal.CLOSE_ENDED
        finally:
            try:
                container.remove(force=True)
            except Exception:
                pass


def put(container, path, text):
    """Write a file in the student's home, creating its directory."""
    code = "import sys, pathlib as p; f = p.Path(sys.argv[1]); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(sys.argv[2])"
    result = container.exec_run(["python3", "-I", "-c", code, f"/home/student/{path}", text], user=service.STUDENT)
    assert result.exit_code == 0, result.output


@real
def test_real_container_is_isolated_and_refuses_forgery(monkeypatch):
    with real_lab(monkeypatch, labs.UNI05) as (container, check, run, _):
        host = container.attrs["HostConfig"]
        assert host["ReadonlyRootfs"] and host["CapDrop"] == ["ALL"]
        assert container.exec_run(["ls", "/sys/class/net"]).output.split() == [b"lo"]
        assert check("E1")["pass"] is False
        # Modules planted by the student must not run inside the verifier.
        run("for m in json safe_inspect re; do echo 'raise SystemExit' > ~/$m.py; done; touch /opt/nexis/x")
        put(container, "Documents/lab5/section2/x", "")
        put(container, "Documents/lab5/section1/x", "")
        assert check("E1")["pass"] is True
        names = "Documents/lab5/section1/student-list"
        put(container, "real", "Walaa Bana Jiana")
        run(f"ln -s ~/real ~/{names}")
        assert check("E2")["pass"] is False
        run(f"rm ~/{names}; mkfifo ~/{names}")
        assert check("E2")["pass"] is False
        run(f"rm ~/{names}")
        put(container, names, "Walaa Bana Jiana")
        assert check("E2")["pass"] is True
        assert not any(check(stage)["pass"] for stage in STAGES[2:])  # Unsolved work fails.


@real
def test_real_container_solve(monkeypatch):
    commands = solutions("UNI05")
    with real_lab(monkeypatch, labs.UNI05) as (_, check, run, closed):
        for stage in STAGES:
            assert check(stage)["pass"] is False, stage
            run(commands[stage])
            assert check(stage)["pass"] is True, stage
        assert closed()

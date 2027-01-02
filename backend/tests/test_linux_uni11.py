"""UNI-11 (CY371 Lab 11): grader, script runner call and API.

The tests marked `real` need a Docker engine; enable them with NEXIS_TEST_REAL_DOCKER=1
after building nexis-linux-uni11:v0.1 (the command is in its Dockerfile). Solving the lab also
needs the solutions, which are not published: set NEXIS_LINUX_SOLUTIONS to that JSON file.
"""
import math
import time
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from test_linux_labs import env  # noqa: F401  (a fixture)
from test_linux_uni05 import LINUX_IMAGES, _load, put, real, solutions

from app.core.config import settings
from app.core.db import SessionLocal
from app.core.models import Challenge
from app.modules.linux_labs import labs, service, uni11
from app.modules.linux_labs.uni11 import FAMILY, PROMPTS, STAGES, evaluate, script_case

verifier = _load("lab11_verifier", LINUX_IMAGES / "uni-11-shell-scripts/lab11_verifier.py")
DONE = {stage: {"pass": True} for stage in STAGES}


def _judge(stage, output, case=None, **state):
    run = {"started": True, "asked": True, "timed_out": False, "output": output} | state
    return evaluate(stage, {"home_exists": True, "invalid_paths": [], "files": {},
                            "run": run | {"case": case or script_case(stage, DONE)}}, DONE)


def _matching(case):
    rows = [row.split(":") for row in case["files"]["relatives"].splitlines()]
    return [row for row in rows if row[2].strip() == case["input"][0]]


def test_family_ignores_spacing_but_not_data(tmp_path):
    (tmp_path / "Family").write_text(FAMILY.replace("   ", "\t"))
    assert evaluate("E1", verifier.collect_snapshot(tmp_path), {})[0]
    (tmp_path / "Family").write_text(FAMILY.replace("26", "27"))
    assert not evaluate("E1", verifier.collect_snapshot(tmp_path), {})[0]


def test_prompts_must_both_appear_in_order():
    assert _judge("E2", "\n".join(PROMPTS))[0]
    assert _judge("E2", f"{PROMPTS[0].upper()}: {PROMPTS[1]}: 12")[0]
    assert not _judge("E2", "\n".join(reversed(PROMPTS)))[0]
    assert not _judge("E2", PROMPTS[0])[0]


def test_only_matching_ages_are_accepted():
    for _ in range(20):  # The case is random.
        case = script_case("E3", DONE)
        rows, prompts = _matching(case), "\n".join(PROMPTS) + "\n"
        assert rows
        ages = [row[3] for row in rows]
        assert _judge("E3", prompts + "\n".join(ages), case)[0]
        assert _judge("E3", prompts + "\n".join(":" + age for age in ages), case)[0]
        assert not _judge("E3", prompts + "\n".join(":".join(row) for row in rows), case)[0]
        assert not _judge("E3", prompts + "\n".join(ages + ["10"]), case)[0]
        assert not _judge("E3", prompts, case)[0]


@pytest.mark.parametrize("stage", ["E4", "E5"])
def test_factorial_result_is_the_last_number(stage):
    case = script_case(stage, DONE)
    number = (case["args"] or case["input"])[0]
    right = math.factorial(int(number))
    assert _judge(stage, f"The factorial of {number} is {right}", case)[0]
    assert not _judge(stage, f"The factorial of {number} is {right + 1}", case)[0]
    assert not _judge(stage, "", case)[0]
    assert not _judge(stage, str(right), case, timed_out=True)[0]
    assert not _judge(stage, str(right), case, started=False)[0]
    assert _judge(stage, str(right), case, asked=False)[0] is (stage == "E4")


def test_no_script_runs_before_its_turn():
    assert script_case("E1", {}) is None
    assert script_case("E2", {}) is None
    assert evaluate("E2", {"home_exists": True, "files": {}}, {})[0] is False


def _container(chunks):
    calls = []

    def exec_run(command, **options):
        calls.append((command, options))
        return SimpleNamespace(output=iter(chunks))
    return SimpleNamespace(exec_run=exec_run, calls=calls)


def test_runner_has_its_own_uid_and_bounded_output():
    container = _container([b'{"output": ', b'"hi"}'])
    assert service.run_script(container, {"script": "x"}) == {"output": "hi"}
    command, options = container.calls[0]
    assert command[:2] == ["python3", "-I"]
    assert options["user"] not in (service.STUDENT, service.VERIFIER)
    for bad in ([b"x" * 40_000] * 1000, [b"not json"], [b"[]"]):
        with pytest.raises(HTTPException):
            service.run_script(_container(bad), {})


def test_stuck_runner_ends_the_container(monkeypatch):
    monkeypatch.setattr(service, "SCRIPT_SECONDS", 0.1)
    killed = []

    def output():
        while not killed:
            time.sleep(0.01)
        yield b""
    container = _container(output())
    container.kill = lambda: killed.append(True)
    with pytest.raises(HTTPException):
        service.run_script(container, {})
    assert killed


def _add_uni11():
    with SessionLocal() as db:
        lab = labs.UNI11
        challenge = Challenge(title=lab.title, description=lab.description, category="Linux", difficulty="Easy",
                              points=100, flag_hash="x", image_name=lab.image)
        db.add(challenge)
        db.commit()
        return challenge.id


def test_api_runs_scripts_only_when_a_checkpoint_needs_them(env, monkeypatch, tmp_path):  # noqa: F811
    client, h, _ = env
    sid = client.post(f"/api/linux-labs/start/{_add_uni11()}", headers=h).json()["session_id"]
    ran = []

    def run_script(container, case):
        ran.append(case["script"])
        if case["script"] == "Ffile.sh":
            output = "\n".join([*PROMPTS, *(row[3] for row in _matching(case))])
        else:
            output = str(math.factorial(int((case["args"] or case["input"])[0])))
        return {"started": True, "asked": True, "timed_out": False, "output": output}
    monkeypatch.setattr(service, "run_script", run_script)
    monkeypatch.setattr(service, "snapshot", lambda container, path: verifier.collect_snapshot(tmp_path))

    def check(stage):
        return client.post(f"/api/linux-labs/{sid}/check/{stage}", headers=h).json()["pass"]
    assert not check("E1") and not check("E4") and ran == []
    (tmp_path / "Family").write_text(FAMILY)
    assert all(check(stage) for stage in STAGES)
    assert ran == ["Ffile.sh", "Ffile.sh", "factorial.sh", "factorial.sh"]


# ---------- real Docker Engine (opt in) ----------

@pytest.fixture()
def container(monkeypatch):
    monkeypatch.setattr(settings, "nexis_allow_docker", True)
    box = service.create_container(service.docker_client(), 0, 0, labs.UNI11.image)
    time.sleep(0.5)  # The home directory is filled right after the start.
    yield box
    try:
        box.remove(force=True)
    except Exception:
        pass


def _grade(container, stage):
    case = script_case(stage, DONE)
    snap = service.snapshot(container, labs.UNI11.verifier)
    return evaluate(stage, snap | {"run": service.run_script(container, case) | {"case": case}}, DONE)


@real
@pytest.mark.parametrize("version", [0, 1])  # Prompts printed with echo, then with read -p.
def test_real_scripts_pass(container, version):
    scripts = solutions("UNI11")
    put(container, "Ffile.sh", scripts["Ffile.sh"][version])
    put(container, "factorial.sh", scripts["factorial.sh"])
    for stage in STAGES[1:]:
        ok, note, _ = _grade(container, stage)
        assert ok, (stage, note)


@real
def test_real_wrong_and_endless_scripts_fail(container):
    for stage in STAGES[1:]:
        assert "missing" in _grade(container, stage)[1]
    put(container, "Ffile.sh", f"echo '{' '.join(PROMPTS)}'; cat *")  # Prints every row.
    assert _grade(container, "E2")[0] and not _grade(container, "E3")[0]
    put(container, "factorial.sh", "echo 120")
    assert not _grade(container, "E5")[0]
    for endless in ("while true; do :; done", "while true; do echo 1; done", "sleep 100 & read a; read b"):
        put(container, "factorial.sh", endless)
        started = time.monotonic()
        assert not _grade(container, "E4")[0]
        assert time.monotonic() - started < 15
    assert container.exec_run(["true"]).exit_code == 0  # The lab itself keeps running.


@real
def test_real_script_is_confined(container):
    put(container, "factorial.sh", "kill -KILL -1")
    container.exec_run(["sleep", "300"], user=service.STUDENT, detach=True)
    case = script_case("E4", DONE)
    with pytest.raises(HTTPException):  # It ended its own runner, and nothing else.
        service.run_script(container, case)
    put(container, "factorial.sh", "id -u; touch /home/student/x && echo WROTE; (setsid sleep 300 &); ls /sys/class/net")
    output = service.run_script(container, case)["output"]
    assert output.startswith("10003") and "WROTE" not in output and output.split()[-1] == "lo"
    owners = container.exec_run(["/bin/bash", "-c", "stat -c %u /proc/[0-9]*"]).output.split()
    assert b"10003" not in owners and owners.count(b"10001") >= 2


@real
def test_real_frozen_runner_cannot_hold_the_server(container, monkeypatch):
    monkeypatch.setattr(service, "SCRIPT_SECONDS", 8)
    put(container, "factorial.sh", "kill -STOP $PPID; sleep 100")
    started = time.monotonic()
    with pytest.raises(HTTPException):
        _grade(container, "E4")
    assert time.monotonic() - started < 20

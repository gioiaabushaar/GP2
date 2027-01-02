"""UNI-10 (CY371 Lab 10): verifier, grader and API.

The tests marked `real` need a Docker engine; enable them with NEXIS_TEST_REAL_DOCKER=1
after building nexis-linux-uni10:v0.1 (the command is in its Dockerfile). Solving the lab also
needs the solutions, which are not published: set NEXIS_LINUX_SOLUTIONS to that JSON file.
"""
import pytest

from test_linux_uni05 import LINUX_IMAGES, _load, put, real, real_lab, solutions

from app.modules.linux_labs import labs
from app.modules.linux_labs.uni10 import EXPECTED, STAGES, evaluate

verifier = _load("lab10_verifier", LINUX_IMAGES / "uni-10-simple-filters/lab10_verifier.py")


@pytest.fixture()
def desktop(tmp_path):
    (tmp_path / "Desktop").mkdir()
    return tmp_path / "Desktop"


def _check(desktop, stage, passed=None):
    if passed is None:  # Everything before this stage is done.
        passed = {earlier: {"pass": True} for earlier in STAGES[:STAGES.index(stage)]}
    return evaluate(stage, verifier.collect_snapshot(desktop.parent), passed)[0]


def _write(desktop, stage):
    for name, text in EXPECTED[stage].items():
        (desktop / name).write_bytes(text.encode() + b"\n")


@pytest.mark.parametrize("stage", STAGES)
def test_each_checkpoint_needs_its_own_files(desktop, stage):
    assert not _check(desktop, stage)
    _write(desktop, stage)
    assert _check(desktop, stage)
    name = next(iter(EXPECTED[stage]))
    (desktop / name).write_bytes(b"extra\n" + (desktop / name).read_bytes())
    assert not _check(desktop, stage)


def test_checkpoints_cannot_be_skipped(desktop):
    for stage in STAGES:
        _write(desktop, stage)
    assert _check(desktop, "E1", {})
    assert not any(_check(desktop, stage, {}) for stage in STAGES[1:])


def test_hand_typed_line_ends_are_accepted_but_wrong_text_is_not(desktop):
    text = EXPECTED["E1"]["group1.txt"]
    _write(desktop, "E1")
    (desktop / "group1.txt").write_bytes(text.replace("\n", " \r\n").encode())
    assert _check(desktop, "E1")
    (desktop / "group1.txt").write_bytes(text.replace("200", "100").encode())
    assert not _check(desktop, "E1")


@pytest.mark.parametrize("gap", ["", " ", "\t"])
def test_task7_accepts_any_spacing_and_the_others_do_not(desktop, gap):
    (desktop / "task7.txt").write_text(EXPECTED["E4"]["task7.txt"].replace("  ", gap))
    assert _check(desktop, "E4")
    (desktop / "task8.txt").write_text(EXPECTED["E5"]["task8.txt"].replace(":", " :"))
    assert not _check(desktop, "E5")


def test_every_file_the_grader_expects_is_collected():
    assert {name for files in EXPECTED.values() for name in files} == set(verifier.FILES)


# ---------- real Docker Engine (opt in) ----------

def _create_groups(container):
    for name, text in EXPECTED["E1"].items():
        put(container, f"Desktop/{name}", text + "\n")


@real
def test_real_container_refuses_unsolved_work(monkeypatch):
    with real_lab(monkeypatch, labs.UNI10) as (container, check, run, _):
        assert check("E1")["pass"] is False
        _create_groups(container)
        assert check("E1")["pass"] is True
        run("ln -s /etc/passwd ~/Desktop/task4.txt")
        assert not any(check(stage)["pass"] for stage in STAGES[1:])


@real
def test_real_container_solve(monkeypatch):
    commands = solutions("UNI10")
    with real_lab(monkeypatch, labs.UNI10) as (container, check, run, closed):
        assert container.exec_run(["/bin/bash", "-c", commands["practice"]]).exit_code == 0
        _create_groups(container)
        assert check("E1")["pass"] is True
        run("cd ~/Desktop")
        for stage in STAGES[1:]:
            assert check(stage)["pass"] is False, stage
            run(commands[stage])
            result = check(stage)
            assert result["pass"] is True, result
        assert closed()

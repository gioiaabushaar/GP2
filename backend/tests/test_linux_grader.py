"""Offline UNI-02 grader tests: do not need Docker, DB or network."""

from app.modules.linux_labs.grader import evaluate, STAGES

HASH = "a" * 64


def s(me=False, cp=False, new=False, lab=True):
    def info(exists):
        return {"exists": exists, "size": 16 if exists else None, "sha256": HASH if exists else None}
    return {"home_exists": True, "assignment_exists": True,
            "lab_exists": lab,
            "invalid_paths": [], "files": {
                "me.txt": info(me and lab), "mycopy.txt": info(cp and lab),
                "newcopy.txt": info(new and lab)}}


def test_successful_progression():
    history = {}
    for stage, snapshot in zip(STAGES, [
        s(me=True), s(me=True, cp=True), s(me=True, new=True),
        s(new=True), s(lab=False),
    ]):
        passed, note, digest = evaluate(stage, snapshot, history)
        assert passed, (stage, note)
        history[stage] = {"pass": True, "me_sha256": digest}
    assert history["E2"]["me_sha256"] == HASH


def test_out_of_order_rejected():
    assert evaluate("E6", s(lab=False), {})[0] is False
    assert evaluate("E3", s(cp=True), {})[0] is False
    assert evaluate("E4", s(new=True), {"E2": {"pass": True, "me_sha256": HASH}})[0] is False


def test_missing_file_and_invalid_paths():
    passed, note, _ = evaluate("E2", s(me=False), {})
    assert not passed and "missing" in note
    snapshot = s(me=True)
    snapshot["invalid_paths"] = ["/home/student/Assignment 2/Lab2/me.txt"]
    assert evaluate("E2", snapshot, {})[0] is False
    snapshot = s(me=True)
    snapshot["files"]["me.txt"]["sha256"] = "bogus"
    assert evaluate("E2", snapshot, {})[0] is False


def test_content_mismatch_rejected():
    snapshot = s(cp=True)
    snapshot["files"]["mycopy.txt"]["sha256"] = "b" * 64
    assert evaluate("E3", snapshot, {"E2": {"pass": True, "me_sha256": HASH}})[0] is False

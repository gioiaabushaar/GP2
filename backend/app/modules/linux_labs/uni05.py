"""Pure host-side evaluation of UNI-05 (CY371 Lab 5) snapshots.

Like UNI-02, it checks the resulting files, not which commands the student typed.
"""

from typing import Any

from .grader import _file, _valid_sha, blocked

STAGES = ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8")


def evaluate(stage: str, snap: dict[str, Any], passed: dict[str, dict]) -> tuple[bool, str, str | None]:
    """Return (passed, explanation, SHA-256 to remember for later stages).

    `passed` comes ONLY from persisted LinuxCheckpoint rows for this session.
    """
    # Later steps move or replace earlier files, so the order is part of the evidence.
    if reason := blocked(STAGES, stage, snap, passed):
        return False, reason, None

    def digest(name: str) -> str | None:
        info = _file(snap, name)
        value = info.get("sha256")
        return value if info.get("exists") is True and _valid_sha(value) else None

    def absent(name: str) -> bool:
        return _file(snap, name).get("exists") is False

    names = passed.get("E2", {}).get("me_sha256")
    personal = passed.get("E5", {}).get("me_sha256")
    if (stage > "E2" and not _valid_sha(names)) or (stage > "E5" and not _valid_sha(personal)):
        return False, "Earlier checkpoint evidence is missing", None

    if stage == "E1":
        ok = snap.get("section1_exists") is True and snap.get("section2_exists") is True
        return ok, "section1 and section2 exist inside lab5" if ok else "Documents/lab5 needs both section1 and section2", None

    if stage == "E2":
        found = digest("section1/student-list")
        ok = found is not None and snap.get("names_present") is True
        return ok, "student-list holds the three names" if ok else "section1/student-list is missing or lacks one of the names", found if ok else None

    if stage == "E3":
        ok = digest("section1/student-list") == names and digest("section2/student-list") == names
        return ok, "Both copies of student-list match" if ok else "section1 and section2 must both hold the same student-list", None

    if stage == "E4":
        ok = (digest("new.file") == names and snap.get("section1_empty") is True
              and digest("section2/student-list") == names)
        return ok, "student-list moved to lab5/new.file; section1 is empty" if ok else "Move evidence is incomplete: check lab5/new.file, section1 and the copy in section2", None

    if stage == "E5":
        found = digest("new.file1")
        ok = found is not None and (_file(snap, "new.file1").get("size") or 0) > 0
        return ok, "Nonempty new.file1 verified; personal content is not checked" if ok else "lab5/new.file1 is missing or empty", found if ok else None

    if stage == "E6":
        ok = snap.get("archive_members") == {"new.file": names, "new.file1": personal}
        return ok, "my-archive.tar holds both files unchanged" if ok else "my-archive.tar must be a plain tar of exactly new.file and new.file1, unchanged", None

    if stage == "E7":
        ok = snap.get("gz_content_sha256") == names and absent("new.file")
        return ok, "new.file is compressed as new.file.gz" if ok else "new.file.gz must replace new.file and hold the same content", None

    ok = digest("new.file") == names and absent("new.file.gz")
    return ok, "new.file is restored unchanged" if ok else "new.file must be back with its content, and new.file.gz gone", None

"""Pure host-side evaluation of fixed, bounded UNI-02 filesystem snapshots.

The snapshot is produced by a root-owned verifier in the immutable lab image.
This is a *local MVP* checker, not a production anti-cheat boundary.
"""

import re
from typing import Any

STAGES = ("E2", "E3", "E4", "E5", "E6")
STAGE_POINTS = 20  # PROPOSED, not the instructor's official grade.
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def _file(snapshot: dict[str, Any], filename: str) -> dict[str, Any]:
    return snapshot.get("files", {}).get(filename, {})


def _valid_sha(value: Any) -> bool:
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def blocked(stages: tuple[str, ...], stage: str, snap: dict[str, Any], passed: dict[str, dict]) -> str | None:
    """Why `stage` cannot be graded yet in a lab whose checkpoints go in order, or None."""
    if stage not in stages:
        raise ValueError("Unknown checkpoint")
    if not isinstance(snap, dict) or snap.get("invalid_paths") or not snap.get("home_exists"):
        return "Workspace is missing or contains an unsupported path"
    for earlier in stages[:stages.index(stage)]:
        if passed.get(earlier, {}).get("pass") is not True:
            return f"Complete {earlier} before this checkpoint"
    return None


def evaluate(stage: str, snap: dict[str, Any], passed: dict[str, dict]) -> tuple[bool, str, str | None]:
    """Return (passed, explanation, E2 SHA256 if newly accepted).

    `passed` comes ONLY from persisted LinuxCheckpoint rows for this session.
    """
    if stage not in STAGES:
        raise ValueError("Unknown checkpoint")
    if not isinstance(snap, dict) or snap.get("invalid_paths") or not snap.get("home_exists"):
        return False, "Workspace is missing or contains an unsupported path", None

    me, copied, renamed = (_file(snap, item) for item in ("me.txt", "mycopy.txt", "newcopy.txt"))
    prior_digest = passed.get("E2", {}).get("me_sha256")

    if stage == "E2":
        size = me.get("size")
        digest = me.get("sha256")
        valid = (
            snap.get("assignment_exists") is True
            and snap.get("lab_exists") is True
            and me.get("exists") is True
            and type(size) is int and 0 < size <= 8192
            and _valid_sha(digest)
        )
        return bool(valid), "Nonempty regular me.txt verified; personal-content semantics not checked" if valid else "me.txt is missing or empty in Assignment 2/Lab2", digest if valid else None

    if not passed.get("E2", {}).get("pass") or not _valid_sha(prior_digest):
        return False, "Complete E2 before this checkpoint", None

    if stage == "E3":
        valid = (snap.get("lab_exists") is True and copied.get("exists") is True
                 and copied.get("sha256") == prior_digest)
        return bool(valid), "Copy matches the SHA-256 recorded at E2" if valid else "Copy is missing or differs from E2", None

    if stage == "E4":
        valid = (passed.get("E3", {}).get("pass") is True
                 and snap.get("lab_exists") is True
                 and renamed.get("exists") is True
                 and copied.get("exists") is False
                 and renamed.get("sha256") == prior_digest)
        return bool(valid), "Renamed copy matches E2; old copy is absent" if valid else "Rename evidence is incomplete", None

    if stage == "E5":
        valid = (passed.get("E4", {}).get("pass") is True
                 and snap.get("lab_exists") is True
                 and renamed.get("exists") is True
                 and renamed.get("sha256") == prior_digest
                 and me.get("exists") is False
                 and copied.get("exists") is False)
        return bool(valid), "Original removed; renamed copy retained" if valid else "Delete evidence is incomplete", None

    valid = (all(passed.get(s, {}).get("pass") is True for s in STAGES[:-1])
             and snap.get("assignment_exists") is True and snap.get("lab_exists") is False)
    return bool(valid), "Lab2 is absent (does not prove which command was used)" if valid else "Cleanup evidence is incomplete", None

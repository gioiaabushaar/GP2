#!/usr/bin/env python3
"""NEXIS Linux Lab 02 stage verifier -- local pilot (not a trusted production grader).

Read-only inspection of student file states; evidence is stored OUTSIDE the student
container. Never records raw name/age text from me.txt.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

VERSION = "0.2.0"
CHECKPOINTS = ("E2", "E3", "E4", "E5", "E6")
CONTAINER_HOME = "/home/student"
MAX_READ_BYTES = 8192


def collect_snapshot(home):
    """Return inspection results for fixed Lab 2 paths, without following symlinks."""
    home = Path(home)
    base = home / "Assignment 2"
    lab = base / "Lab2"
    invalid = []
    diagnostics = []

    def is_plain_dir(path):
        try:
            mode = path.lstat().st_mode
            # A Windows directory junction must not be accepted as an ordinary directory.
            is_junction = getattr(path, "is_junction", lambda: False)()
            if stat.S_ISLNK(mode) or is_junction:
                invalid.append(str(path))
                diagnostics.append({"path": path.name, "reason": "symlink_or_junction"})
                return False
            if not stat.S_ISDIR(mode):
                invalid.append(str(path))
                diagnostics.append({"path": path.name, "reason": "not_a_directory"})
                return False
            return True
        except FileNotFoundError:
            return False
        except OSError as exc:  # e.g. the student removed group access with chmod
            invalid.append(str(path))
            diagnostics.append({"path": path.name, "reason": type(exc).__name__, "errno": exc.errno})
            return False

    def file_info(path, parents_ok):
        info = {"exists": False, "sha256": None, "size": None}
        if not parents_ok:
            return info
        try:
            mode = path.lstat().st_mode
            if not stat.S_ISREG(mode):
                invalid.append(str(path))
                diagnostics.append({"path": path.name, "reason": "not_regular_file"})
                return info
            # Windows-only local TEST fallback: buffered binary file open.
            # Windows has different no-follow semantics. Do not trust this for
            # production or treat local Windows tests as container security tests.
            if os.name == "nt":
                with path.open("rb") as stream:
                    meta = os.fstat(stream.fileno())
                    data = stream.read(MAX_READ_BYTES + 1)
            else:
                # O_NONBLOCK: if the file is swapped for a FIFO after lstat, open() must
                # not wait for a writer. fstat below then rejects it.
                flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
                fd = os.open(path, flags)
                try:
                    meta = os.fstat(fd)
                    data = os.read(fd, MAX_READ_BYTES + 1)
                finally:
                    os.close(fd)
            if (not stat.S_ISREG(meta.st_mode) or meta.st_size > MAX_READ_BYTES
                    or len(data) > MAX_READ_BYTES or len(data) != meta.st_size):
                invalid.append(str(path))
                diagnostics.append({"path": path.name, "reason": "size_or_type_mismatch"})
                return info
            info.update(exists=True, size=len(data), sha256=hashlib.sha256(data).hexdigest())
        except FileNotFoundError:
            pass
        except OSError as exc:
            invalid.append(str(path))
            diagnostics.append({"path": path.name, "reason": type(exc).__name__, "errno": exc.errno})
        return info

    home_ok = is_plain_dir(home)
    base_ok = home_ok and is_plain_dir(base)
    lab_ok = base_ok and is_plain_dir(lab)
    files = {name: file_info(lab / name, lab_ok) for name in ("me.txt", "mycopy.txt", "newcopy.txt")}
    return {"home_exists": home_ok, "assignment_exists": base_ok,
            "lab_exists": lab_ok, "files": files,
            "invalid_paths": invalid, "diagnostics": diagnostics}




def command(args, timeout=20):
    try:
        return subprocess.run(args, text=True, capture_output=True, check=True, timeout=timeout)
    except FileNotFoundError as exc:
        raise RuntimeError(f"Command unavailable: {args[0]} (Docker installed/running?)") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Inspection command timed out") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "Docker command failed").strip()[:600]
        raise RuntimeError(detail) from exc


def docker_metadata(name):
    r = command(["docker", "inspect", name])
    result = json.loads(r.stdout)[0]
    labels = result.get("Config", {}).get("Labels") or {}
    if labels.get("nexis.lab2_pilot") != "true":
        raise RuntimeError("Refusing to inspect a container without nexis.lab2_pilot=true")
    if not result.get("State", {}).get("Running"):
        raise RuntimeError("Pilot container is not running")
    return result["Id"]


def docker_snapshot(name):
    # Python script packaged into read-only image at build time; cannot be replaced
    # through the student's writable /home/student directory.
    r = command(["docker", "exec", "--user", "10001:10001", name,
                 "python3", "-B", "/opt/nexis/lab2_verifier.py", "--snapshot-only"])
    return json.loads(r.stdout)


def get_evidence(path, source_id):
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("source_id") != source_id:
            raise RuntimeError("Evidence belongs to another session: choose a new --evidence path")
        return data
    return {"schema_version": 1, "verifier_version": VERSION, "source_id": source_id, "checkpoints": {}}


def evaluate(stage, snap, evidence):
    if snap["invalid_paths"] or not snap["home_exists"]:
        # Path basenames/reason codes only; never log personal file contents.
        issues = snap.get("diagnostics", [])
        detail = json.dumps(issues, separators=(",", ":"))[:400] if issues else "home_missing_or_unreadable"
        return False, "Unsafe/missing directory or unsupported path: " + detail, {}
    fs = snap["files"]
    passed = evidence["checkpoints"]
    digest = passed.get("E2", {}).get("data", {}).get("me_sha256")
    if stage == "E2":
        ok = snap["assignment_exists"] and snap["lab_exists"] and fs["me.txt"]["exists"] and 0 < (fs["me.txt"]["size"] or 0) <= MAX_READ_BYTES
        return bool(ok), "me.txt exists and has nonempty content (name/age semantics require review)", {"me_sha256": fs["me.txt"]["sha256"] if ok else None}
    if stage in ("E3", "E4", "E5") and not (passed.get("E2", {}).get("pass") and digest):
        return False, "E2 must pass before this checkpoint", {}
    if stage == "E3":
        ok = snap["lab_exists"] and fs["mycopy.txt"]["exists"] and fs["mycopy.txt"]["sha256"] == digest
        return bool(ok), "mycopy.txt matches earlier me.txt digest", {}
    if stage == "E4":
        ok = (passed.get("E3", {}).get("pass") and snap["lab_exists"]
              and fs["newcopy.txt"]["exists"] and not fs["mycopy.txt"]["exists"]
              and fs["newcopy.txt"]["sha256"] == digest)
        return bool(ok), "newcopy.txt matches earlier content, mycopy.txt is absent", {}
    if stage == "E5":
        ok = (passed.get("E4", {}).get("pass") and snap["lab_exists"]
              and fs["newcopy.txt"]["exists"] and fs["newcopy.txt"]["sha256"] == digest
              and not fs["me.txt"]["exists"] and not fs["mycopy.txt"]["exists"])
        return bool(ok), "after Step 17: newcopy.txt remains, me.txt/mycopy.txt absent", {}
    if stage == "E6":
        prerequisites = all(passed.get(s, {}).get("pass") for s in ("E2", "E3", "E4", "E5"))
        ok = prerequisites and snap["assignment_exists"] and not snap["lab_exists"]
        return bool(ok), "Lab2 absent after prior checkpoint evidence (does not prove command used)", {}
    raise ValueError(f"Unsupported stage: {stage}")


def persist(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", choices=["local", "docker"])
    ap.add_argument("--home", help="Local test home directory (only in --source local mode)")
    ap.add_argument("--container", default="nexis-linux-lab2-pilot")
    ap.add_argument("--evidence", default="pilot_evidence.json")
    ap.add_argument("--stage", choices=CHECKPOINTS)
    ap.add_argument("--snapshot-only", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--diagnose", action="store_true", help="Print path/checkpoint diagnostics without personal file contents")
    args = ap.parse_args(argv)
    if args.snapshot_only:
        print(json.dumps(collect_snapshot(CONTAINER_HOME), sort_keys=True))
        return 0
    if args.diagnose:
        if not args.home:
            ap.error("--diagnose requires --home")
        snap = collect_snapshot(args.home)
        print(json.dumps({
            "platform": sys.platform,
            "home_exists": snap["home_exists"],
            "assignment_exists": snap["assignment_exists"],
            "lab_exists": snap["lab_exists"],
            "files_present": {k: v["exists"] for k, v in snap["files"].items()},
            "invalid_path_names": [Path(p).name for p in snap["invalid_paths"]],
            "diagnostics": snap["diagnostics"],
        }, indent=2))
        return 0
    if args.source is None or args.stage is None:
        ap.error("--source and --stage are required")
    if args.source == "local":
        if not args.home:
            ap.error("--home is required for --source local")
        home = Path(args.home).resolve(strict=True)
        source_id = "local:" + str(home)
        snap = collect_snapshot(home)
    else:
        source_id = "docker:" + docker_metadata(args.container)
        snap = docker_snapshot(args.container)
    evidence_path = Path(args.evidence)
    evidence = get_evidence(evidence_path, source_id)
    ok, note, extra = evaluate(args.stage, snap, evidence)
    record = {"pass": ok, "checked_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "note": note, "data": extra}
    evidence["checkpoints"][args.stage] = record
    persist(evidence_path, evidence)
    print(json.dumps({"stage": args.stage, "pass": ok, "note": note,
                      "evidence_file": str(evidence_path)}, indent=2))
    return 0 if ok else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

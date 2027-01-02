#!/usr/bin/env python3
"""NEXIS UNI-05 verifier: prints one JSON snapshot of fixed Lab 5 paths.

It only reports facts; backend/app/modules/linux_labs/uni05.py decides what passes.
Never prints file contents: new.file1 holds the student's name and age.
"""
import json
import re
import sys
from pathlib import Path

# python -I leaves the script's own directory off sys.path. This one is root-owned and read-only.
sys.path.insert(0, "/opt/nexis")
from safe_inspect import MAX_ARCHIVE_BYTES, Inspector, file_info, gunzip, sha256, tar_members  # noqa: E402

HOME = "/home/student"
NAMES = {"walaa", "bana", "jiana"}


def collect_snapshot(home):
    seen = Inspector()
    home = Path(home)
    documents = home / "Documents"
    lab = documents / "lab5"
    home_ok = seen.directory(home)
    lab_ok = home_ok and seen.directory(documents) and seen.directory(lab)
    sections = {name: lab_ok and seen.directory(lab / name) for name in ("section1", "section2")}

    def read(name, parent_ok, **limit):
        return seen.read(lab / name, **limit) if parent_ok else None

    content = {
        "section1/student-list": read("section1/student-list", sections["section1"]),
        "section2/student-list": read("section2/student-list", sections["section2"]),
        "new.file": read("new.file", lab_ok),
        "new.file1": read("new.file1", lab_ok),
        "new.file.gz": read("new.file.gz", lab_ok),
        "my-archive.tar": read("my-archive.tar", lab_ok, limit=MAX_ARCHIVE_BYTES),
    }
    student_list = content["section1/student-list"] or b""
    words = set(re.findall(r"[a-z]+", student_list.decode("utf-8", "replace").lower()))
    return {
        "home_exists": home_ok,
        "lab_exists": lab_ok,
        "section1_exists": sections["section1"],
        "section2_exists": sections["section2"],
        "section1_empty": sections["section1"] and seen.is_empty(lab / "section1"),
        "files": {name: file_info(data) for name, data in content.items()},
        "names_present": NAMES <= words,
        "archive_members": tar_members(content["my-archive.tar"]),
        "gz_content_sha256": sha256(gunzip(content["new.file.gz"])),
        "invalid_paths": seen.invalid_paths,
        "diagnostics": seen.diagnostics,
    }


if __name__ == "__main__":
    print(json.dumps(collect_snapshot(HOME), sort_keys=True))

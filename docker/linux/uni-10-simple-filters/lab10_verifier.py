#!/usr/bin/env python3
"""NEXIS UNI-10 verifier: prints one JSON snapshot of fixed files on the Desktop.

It only reports hashes; backend/app/modules/linux_labs/uni10.py decides what passes.
"""
import json
import sys
from pathlib import Path

# python -I leaves the script's own directory off sys.path. This one is root-owned and read-only.
sys.path.insert(0, "/opt/nexis")
from safe_inspect import Inspector, file_info, text_hashes  # noqa: E402

HOME = "/home/student"
FILES = ("group1.txt", "group2.txt", "task4.txt", "task5.txt", "task6.txt", "task7.txt",
         "task8.txt", "task9.txt", "group3.txt", "group1up.txt", "group2new.txt")


def collect_snapshot(home):
    seen = Inspector()
    home = Path(home)
    desktop = home / "Desktop"
    home_ok = seen.directory(home)
    desktop_ok = home_ok and seen.directory(desktop)
    content = {name: seen.read(desktop / name) if desktop_ok else None for name in FILES}
    return {
        "home_exists": home_ok,
        "desktop_exists": desktop_ok,
        "files": {name: file_info(data) | text_hashes(data) for name, data in content.items()},
        "invalid_paths": seen.invalid_paths,
        "diagnostics": seen.diagnostics,
    }


if __name__ == "__main__":
    print(json.dumps(collect_snapshot(HOME), sort_keys=True))

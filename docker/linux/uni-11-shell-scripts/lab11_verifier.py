#!/usr/bin/env python3
"""NEXIS UNI-11 verifier: prints one JSON snapshot of the Family file.

It only reports hashes. The scripts are run separately by run_script.py, never by this
process, and backend/app/modules/linux_labs/uni11.py decides what passes.
"""
import json
import sys
from pathlib import Path

# python -I leaves the script's own directory off sys.path. This one is root-owned and read-only.
sys.path.insert(0, "/opt/nexis")
from safe_inspect import Inspector, file_info, text_hashes  # noqa: E402

HOME = "/home/student"


def collect_snapshot(home):
    seen = Inspector()
    home = Path(home)
    home_ok = seen.directory(home)
    family = seen.read(home / "Family") if home_ok else None
    return {
        "home_exists": home_ok,
        "files": {"Family": file_info(family) | text_hashes(family)},
        "invalid_paths": seen.invalid_paths,
        "diagnostics": seen.diagnostics,
    }


if __name__ == "__main__":
    print(json.dumps(collect_snapshot(HOME), sort_keys=True))

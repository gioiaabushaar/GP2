#!/usr/bin/env python3
"""Runs one student script on given input and prints what it wrote, as JSON.

Started by the backend under its own uid. The script is hostile code with that same uid,
so nothing here decides a grade: the backend compares the output on the host.

Argument (JSON): {"script": name in the student's home, "args": [...], "input": [lines],
                  "files": {name: text}}   files are placed in the working directory
"""
import json
import os
import pty
import select
import signal
import sys
import tempfile
import termios
import time
from pathlib import Path

HOME = Path("/home/student")
SECONDS = 5
MAX_OUTPUT_BYTES = 8192
QUIET_SECONDS = 0.3  # Output has stopped: the script is probably waiting for input.
FIRST_OUTPUT_SECONDS = 1.5


def kill_scripts():
    """End everything else this uid is running, including what a script left behind."""
    try:
        os.kill(-1, signal.SIGKILL)
    except OSError:  # Nothing to kill.
        pass


def start(script, args, cwd):
    pid, terminal = pty.fork()  # A terminal, because "read -p" prints no prompt without one.
    if pid == 0:
        try:
            settings = termios.tcgetattr(0)
            settings[3] &= ~termios.ECHO  # Keep the typed input out of the output.
            termios.tcsetattr(0, termios.TCSANOW, settings)
            os.chdir(cwd)
            os.execve("/bin/bash", ["bash", str(script), *args],
                      {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": cwd, "TERM": "dumb", "LANG": "C.UTF-8"})
        finally:
            os._exit(127)
    return terminal


def converse(terminal, lines):
    """Feed one line each time the output goes quiet; return (output, asked first, timed out)."""
    deadline = time.monotonic() + SECONDS
    output, pending, asked = b"", list(lines), False
    quiet_at = time.monotonic() + FIRST_OUTPUT_SECONDS
    while len(output) < MAX_OUTPUT_BYTES:
        now = time.monotonic()
        if now >= deadline:
            return output, asked, True
        if pending and now >= quiet_at:
            asked = asked or bool(output.strip())
            os.write(terminal, pending.pop(0).encode() + b"\n")
            quiet_at = now + QUIET_SECONDS
        until = min(deadline, quiet_at) if pending else deadline
        if select.select([terminal], [], [], max(0, until - now))[0]:
            try:
                chunk = os.read(terminal, 1024)
            except OSError:  # Linux reports a closed terminal as an error.
                break
            if not chunk:
                break
            output += chunk
            quiet_at = time.monotonic() + QUIET_SECONDS
    return output[:MAX_OUTPUT_BYTES], asked, False


def main():
    case = json.loads(sys.argv[1])
    script = HOME / case["script"]
    result = {"started": False, "asked": False, "timed_out": False, "output": ""}
    kill_scripts()
    if script.is_file() and os.access(script, os.R_OK):
        with tempfile.TemporaryDirectory(dir="/tmp") as cwd:
            for name, text in case["files"].items():
                Path(cwd, name).write_text(text)
            output, asked, timed_out = converse(start(script, case["args"], cwd), case["input"])
            kill_scripts()
        result = {"started": True, "asked": asked, "timed_out": timed_out,
                  "output": output.decode("utf-8", "replace").replace("\r", "")}
    print(json.dumps(result))


if __name__ == "__main__":
    main()

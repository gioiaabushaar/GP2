"""Evaluation of UNI-11 (CY371 Lab 11): a data file and the output of two student scripts.

The scripts run inside the student's container on random input chosen here, and their
output is judged here, so printing a fixed answer does not pass.
"""

import math
import random
import re
from typing import Any

from .grader import _file, blocked
from .uni10 import sha256_text

STAGES = ("E1", "E2", "E3", "E4", "E5")
FAMILY = """\
1:walaa   :Engineer   :26
2:Jiana   :Student    :5
3:Bana    :Student    :10
4:Ahmad   :Student    :12
5:Hussein :Professor  :37
6:Omar    :Doctor     :30
7:Qasem   :Pharmacist :40"""
PROMPTS = ("Please insert a job name", "Please insert the name of the script family file")

_NAMES = ("Salma", "Yousef", "Huda", "Karim", "Dina", "Faris", "Mona")
_JOBS = ("Nurse", "Pilot", "Chef")
_DATA_FILE = "relatives"


def script_case(stage: str, passed: dict[str, dict]) -> dict | None:
    """Random input for the script this checkpoint runs; None when nothing should run."""
    if any(passed.get(earlier, {}).get("pass") is not True for earlier in STAGES[:STAGES.index(stage)]):
        return None
    if stage in ("E2", "E3"):
        ages = random.sample(range(11, 99), len(_NAMES))
        jobs = [*_JOBS, *_JOBS, _JOBS[0]]
        random.shuffle(jobs)
        rows = [f"{n}:{name:<8}:{job:<11}:{age}" for n, (name, job, age) in enumerate(zip(_NAMES, jobs, ages), 1)]
        return {"script": "Ffile.sh", "args": [], "input": [random.choice(_JOBS), _DATA_FILE],
                "files": {_DATA_FILE: "\n".join(rows) + "\n"}}
    number = str(random.randint(4, 12))
    if stage == "E4":
        return {"script": "factorial.sh", "args": [number], "input": [], "files": {}}
    if stage == "E5":
        return {"script": "factorial.sh", "args": [], "input": [number], "files": {}}
    return None


def _after_prompts(output: str) -> str | None:
    """What was printed after both prompts, or None if one is missing or out of order."""
    for prompt in PROMPTS:
        found = re.search(r"\s+".join(prompt.split()), output, re.IGNORECASE)
        if not found:
            return None
        output = output[found.end():]
    return output


def evaluate(stage: str, snap: dict[str, Any], passed: dict[str, dict]) -> tuple[bool, str, str | None]:
    """Return (passed, explanation, None). `passed` comes ONLY from persisted rows."""
    if reason := blocked(STAGES, stage, snap, passed):
        return False, reason, None
    if stage == "E1":
        ok = _file(snap, "Family").get("compact") == sha256_text(FAMILY.replace(" ", ""))
        return ok, "Family verified" if ok else "Family is missing from your home directory or its data differs", None

    run = snap["run"]
    case, output = run["case"], run["output"]
    script = case["script"]
    if run.get("started") is not True:
        return False, f"{script} is missing from your home directory or cannot be read", None
    if run.get("timed_out") is True:
        return False, f"{script} did not finish within 5 seconds", None
    numbers = re.findall(r"\d+", output)

    if stage == "E2":
        ok = _after_prompts(output) is not None
        return ok, "Ffile.sh prints both prompts in order" if ok else "Ffile.sh must print both prompts, in order", None
    if stage == "E3":
        job = case["input"][0]
        rows = [row.split(":") for row in case["files"][_DATA_FILE].splitlines()]
        expected = [age for _, _, work, age in rows if work.strip() == job]
        printed = _after_prompts(output) or ""
        ok = re.findall(r"\d+", printed) == expected and not any(name in printed for name in _NAMES)
        return ok, "Ffile.sh prints only the matching ages" if ok else "With another family file, Ffile.sh did not print exactly the ages of the matching rows", None

    number = (case["args"] or case["input"])[0]
    if stage == "E5" and run.get("asked") is not True:
        return False, "Without an argument, factorial.sh must ask for a number before reading it", None
    ok = bool(numbers) and numbers[-1] == str(math.factorial(int(number)))
    return ok, "factorial.sh computed the right result" if ok else f"factorial.sh gave the wrong result for {number}", None

"""Pure host-side evaluation of UNI-10 (CY371 Lab 10) snapshots.

The course sheet only shows the output of tasks 4-9 on screen. NEXIS asks the student to
save each output in a file, because that is what can be checked.
"""

import hashlib
from typing import Any

from .grader import _file, blocked

GROUP1 = """\
root:x:0:root
bin:x:1:root,bin,daemon
users:x:200:henry,image,enquiry
adm:x:25:adm,daemon,listen
dialout:x:18:root,henry
lp:x:19:lp
ftp:x:50:"""
GROUP2 = """\
root:x:0:root
bin:x:1:root,bin,daemon
users:x:100:henry,image,enquiry
adm:x:25:adm,daemon,listen
dialout:x:19:root,henry
lp:x:18:lp
ftp:x:50:
cron:x:16:cron"""

TASK4 = """\
root:x:0:root
bin:x:1:root,bin,daemon
users:x:100:henry,image,enquiry
adm:x:25:adm,daemon,listen"""
TASK5 = """\
lp:x:18:lp
ftp:x:50:
cron:x:16:cron"""
TASK6 = """\
root:
bin:x
users
adm:x
dialo
lp:x:
ftp:x
cron:"""
TASK7 = """\
root  :0:
bin:  1:r
user  x:2
adm:  25:
dial  t:x
lp:x  9:l
ftp:  50:"""
TASK8 = """\
root:0
bin:1
users:200
adm:25
dialout:18
lp:19
ftp:50"""
TASK9 = """\
0
1
200
25
18
19
50"""

# Checkpoint -> {file on the Desktop: expected text}
EXPECTED = {
    "E1": {"group1.txt": GROUP1, "group2.txt": GROUP2},
    "E2": {"task4.txt": TASK4, "task5.txt": TASK5},
    "E3": {"task6.txt": TASK6},
    "E4": {"task7.txt": TASK7},
    "E5": {"task8.txt": TASK8},
    "E6": {"task9.txt": TASK9},
    "E7": {"group3.txt": "\n".join(GROUP1.split("\n")[:2])},
    "E8": {"group1up.txt": GROUP1.upper()},
    "E9": {"group2new.txt": GROUP2.replace(" ", "_")},
}
STAGES = tuple(EXPECTED)
# The sheet shows a gap between the two parts of task 7 without naming a delimiter.
ANY_SPACING = {"task7.txt"}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _matches(snap: dict[str, Any], name: str, text: str) -> bool:
    kind = "text"
    if name in ANY_SPACING:
        kind, text = "compact", text.replace(" ", "")
    return _file(snap, name).get(kind) == sha256_text(text)


def evaluate(stage: str, snap: dict[str, Any], passed: dict[str, dict]) -> tuple[bool, str, str | None]:
    """Return (passed, explanation, None). `passed` comes ONLY from persisted rows."""
    if reason := blocked(STAGES, stage, snap, passed):
        return False, reason, None
    for name, text in EXPECTED[stage].items():
        if _file(snap, name).get("exists") is not True:
            return False, f"Desktop/{name} is missing", None
        if not _matches(snap, name, text):
            return False, f"Desktop/{name} does not hold the expected text", None
    return True, " and ".join(EXPECTED[stage]) + " verified", None

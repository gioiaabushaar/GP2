"""The approved Linux labs. To add one: build its image, write its grader, add it to LABS.

A lab is found by the image of its Challenge row, so a student can only ever start an
image listed here.
"""

from collections.abc import Callable
from dataclasses import dataclass

from . import grader, uni05, uni10, uni11


@dataclass(frozen=True)
class Checkpoint:
    id: str  # Two characters: the width of LinuxCheckpoint.stage.
    points: int  # PROPOSED, not the instructor's official grade.
    task: str
    sample: str = ""  # Text shown exactly as written: a file to create or an output to produce.


@dataclass(frozen=True)
class Lab:
    code: str
    title: str
    description: str
    image: str
    verifier: str  # Path inside the image.
    evaluate: Callable[[str, dict, dict], tuple[bool, str, str | None]]
    checkpoints: tuple[Checkpoint, ...]  # In order; passing the last one ends the lab.
    practice: tuple[str, ...] = ()  # Shown to the student, not graded.
    difficulty: str = "Easy"
    # For checkpoints that run a student script: the input to run it on, or None.
    script_case: Callable[[str, dict], dict | None] | None = None

    @property
    def stages(self) -> list[str]:
        return [checkpoint.id for checkpoint in self.checkpoints]

    def points(self, stages) -> int:
        return sum(c.points for c in self.checkpoints if c.id in stages)


UNI02 = Lab(
    code="UNI02",
    title="UNI-02 — Basic Linux Commands",
    description="Local pilot: create, copy, rename, delete, and clean up Linux files in a private Ubuntu sandbox.",
    image="nexis-linux-uni02:v0.1",
    verifier="/opt/nexis/lab2_verifier.py",
    evaluate=grader.evaluate,
    checkpoints=tuple(Checkpoint(stage, grader.STAGE_POINTS, task) for stage, task in zip(grader.STAGES, (
        "Create a non-empty me.txt in Assignment 2/Lab2.",
        "Copy me.txt to mycopy.txt without changing its contents.",
        "Rename mycopy.txt to newcopy.txt.",
        "Remove me.txt while keeping newcopy.txt.",
        "Remove the Lab2 directory to complete the challenge.",
    ), strict=True)),
)

UNI05 = Lab(
    code="UNI05",
    title="UNI-05 — Linux File System (Part 2)",
    description="Build a directory tree, then copy, move, archive and compress files in a private Ubuntu sandbox.",
    image="nexis-linux-uni05:v0.1",
    verifier="/opt/nexis/lab5_verifier.py",
    evaluate=uni05.evaluate,
    checkpoints=(
        Checkpoint("E1", 10, "In Documents, create lab5 with two subdirectories, section1 and section2, using a single command line."),
        Checkpoint("E2", 10, "From Documents, create section1/student-list holding three names: Walaa, Bana, Jiana. Then display it."),
        Checkpoint("E3", 15, "From section1, copy student-list into section2, and confirm that the copy has the same content."),
        Checkpoint("E4", 15, "From section1, move student-list up into lab5 under the name new.file. section1 must end up empty."),
        Checkpoint("E5", 10, "In lab5, count the lines, words and characters of new.file, then create new.file1 with your name and age."),
        Checkpoint("E6", 15, "Archive new.file and new.file1 into my-archive.tar, then list what the archive holds."),
        Checkpoint("E7", 15, "Compress new.file with gzip and confirm the result."),
        Checkpoint("E8", 10, "Decompress it again, and confirm that new.file is back."),
    ),
    practice=(
        "Show your current directory, and the absolute path of your home directory.",
        "List the directories in your current path, then show a long listing with their attributes.",
        "List the files whose names begin with a dot.",
        "List filenames in reverse order, then list the full tree recursively.",
    ),
)

UNI10 = Lab(
    code="UNI10",
    title="UNI-10 — Simple Filters",
    description="Compare, slice and transform text files with Linux filter commands in a private Ubuntu sandbox.",
    image="nexis-linux-uni10:v0.1",
    verifier="/opt/nexis/lab10_verifier.py",
    evaluate=uni10.evaluate,
    checkpoints=(
        Checkpoint("E1", 10, "On the Desktop, create group1.txt and group2.txt with these contents, then display both.",
                   f"group1.txt\n----------\n{uni10.GROUP1}\n\ngroup2.txt\n----------\n{uni10.GROUP2}"),
        Checkpoint("E2", 15, "Filter group2.txt to produce each of these two outputs. Save the first as task4.txt and the second as task5.txt.",
                   f"task4.txt\n---------\n{uni10.TASK4}\n\ntask5.txt\n---------\n{uni10.TASK5}"),
        Checkpoint("E3", 10, "Filter group2.txt to produce this output, and save it as task6.txt.", uni10.TASK6),
        Checkpoint("E4", 15, "Filter group1.txt to produce this output, and save it as task7.txt. Any spacing between the two parts is accepted.", uni10.TASK7),
        Checkpoint("E5", 10, "Filter group1.txt to produce this output, and save it as task8.txt.", uni10.TASK8),
        Checkpoint("E6", 10, "Print only the third column of group1.txt, and save it as task9.txt.", uni10.TASK9),
        Checkpoint("E7", 10, "Copy the first two lines of group1.txt into group3.txt. Then compare the two files with cmp and explain the result."),
        Checkpoint("E8", 10, "Convert the lowercase letters of group1.txt to uppercase, save the result as group1up.txt, and display it."),
        Checkpoint("E9", 10, "Replace the spaces in group2.txt with underscores, save the result as group2new.txt, and display it."),
    ),
    practice=(
        "After checkpoint E1, compare the two files byte by byte, line by line and side by side. Count the differences each way.",
        "Generate the MD5 checksums of both files with md5sum and compare them.",
        "Find a command that joins the two files.",
        "Predict what uniq and uniq -d print for group2.txt, then run them.",
        "Save every output on the Desktop. Only the files named in the checkpoints are graded.",
    ),
)

UNI11 = Lab(
    code="UNI11",
    title="UNI-11 — Shell Scripts",
    description="Write Bash scripts that read input, search a file and compute a result in a private Ubuntu sandbox.",
    image="nexis-linux-uni11:v0.1",
    verifier="/opt/nexis/lab11_verifier.py",
    evaluate=uni11.evaluate,
    script_case=uni11.script_case,
    checkpoints=(
        Checkpoint("E1", 20, "In your home directory, create a file named Family with this data. Spacing does not matter.", uni11.FAMILY),
        Checkpoint("E2", 20, "Create Ffile.sh in your home directory. It prints the first prompt and reads a job, then prints the second prompt and reads a file name.",
                   "\n".join(uni11.PROMPTS)),
        Checkpoint("E3", 25, "Extend Ffile.sh: use grep to search that file for the job, and print only the ages (the last column) of the matching family members."),
        Checkpoint("E4", 20, "Create factorial.sh in your home directory. It prints the factorial of the number given as its argument, as the last number it prints."),
        Checkpoint("E5", 15, "Extend factorial.sh: when no argument is given, it asks for the number and reads it from the keyboard."),
    ),
    practice=(
        "Write your scripts with nano. Run them with bash, for example: bash Ffile.sh. Running them as ./Ffile.sh is disabled in this sandbox.",
        "Try your scripts yourself before checking. The checker runs them with other names, ages and numbers, and stops them after 5 seconds.",
    ),
)

LABS = {lab.image: lab for lab in (UNI02, UNI05, UNI10, UNI11)}


def lab_for(challenge) -> Lab | None:
    """The approved lab behind a Challenge row, or None."""
    return LABS.get(challenge.image_name) if challenge and challenge.category == "Linux" else None

"""Reviewed AI mentor material for Linux labs. No database, Docker or network.

To give another lab a mentor: add its entry to MENTORS, add ai_mentor/knowledge_base/<code>.md with
one "<checkpoint> checks ..." line per checkpoint, and run the seed, which stores the Writeup.
"""

import re
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from . import labs, mentor_topics
from .mentor_topics import Topic

DOCS = Path(__file__).resolve().parents[1] / "ai_mentor/knowledge_base"
ARABIC = re.compile(r"[\u0600-\u06ff]")
CHECKPOINT = re.compile(r"(?<![A-Za-z0-9])[A-Z]\d(?![A-Za-z0-9])", re.IGNORECASE)

# Asking for a command to type, for the command of a checkpoint, or for the script is asking for the answer.
ASKS_FOR_ANSWER = re.compile(
    r"\bcommands?\b.*\bexact(?:ly)?\b|\bexact(?:ly)?\b.*\bcommands?\b"
    r"|\bwhat\s+(?:do|should|must|to)\b.{0,15}\b(?:type|write|enter)\b"
    r"|\b(?:write|give|send)\s+(?:me|it)\b.{0,40}\b(?:script|code|commands?)\b",
    re.IGNORECASE | re.DOTALL,
)

# Letters outside the Latin and Arabic blocks: the local model sometimes drifts into another language.
FOREIGN_LETTER = re.compile(r"(?![\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff])[^\W\d_\u0000-\u024f]")

# In all patterns below, naming a command or explaining it with generic file names is allowed.
FILTER_COMMANDS = (  # A filter with an option, a quoted program, a character range or a number.
    r"\b(?:head|tail|cut|paste|tr|sed|awk|column|pr|fold|grep)\b"
    r"[\s`]+(?:(?:command|option|with|using|and|the|its)[\s`]+){0,3}"
    r"(?:-\w|['\"\[{<$]|\d|[a-z0-9]-[a-z0-9]\b)"
    r"|(?<!\w)-[cdfn]\s?['\"]?[\d:]"  # the option on its own, such as "the -f8 option"
)
SCRIPT_CODE = (  # Bash statements that make up a script, in any order.
    r"\$\(|\$#|\b\w+=(?:[\"'`]?\$|\d)|\*="  # substitution, argument count, assignment
    r"|\b(?:for|while|until|if)\s*(?:\[|\(\()|\bfor\s+\w+\s+in\s+[`\"'${(\d]"
    r"|\[\s*(?:-[a-z]\b|[\"$])"
    r"|(?:[`;&|]|^)\s*read\s+\w|\bread\s+[a-z_]\w*\s*[`;]|\bread\s+-\w"
    r"|\bseq\s+[-\d$]|\btest\s+-\w|\b(?:let|expr)\s+[\w$\"']+\s*[=*\\]"
    r"|\|\s*`?(?:cut|awk|sed|grep|tail|head|tr)\b"
    r"|\b(?:echo|printf)\s+[\"']?please\b"
)


def _names(names: tuple[str, ...]) -> str:
    return "(?:" + "|".join(rf"\b{re.escape(name)}" for name in names) + ")"


def file_commands(*names: str) -> str:
    """A file command that uses the lab's own names, an option, a wildcard or a redirect."""
    return (
        rf"\b(?:cp|mv|rm|rmdir|mkdir|touch|nano|vim?|echo|printf|cat|tee)\b[^\n]{{0,80}}?(?:{_names(names)}|>)"
        r"|\b(?:cp|mv|rm|rmdir|mkdir)\b[\s`]+(?:-\w|\*)"
        rf"|{writes_to(*names)}"
    )


def archive_commands(*names: str) -> str:
    """Archive, compress or count commands on the lab's own names, or with their options."""
    return (
        rf"(?<![.\w])(?:tar|gzip|gunzip|zcat|wc)\b[^\n]{{0,80}}?{_names(names)}"
        r"|\b(?:tar|gzip|gunzip|wc)\b[\s`]+-\w|\btar\b[\s`]+[cxtvfz]{2,}\b"
    )


def writes_to(*names: str) -> str:
    return rf">\s*\S*{_names(names)}"


def _any(*patterns: str) -> re.Pattern:
    return re.compile("|".join(patterns), re.IGNORECASE | re.MULTILINE)


@dataclass(frozen=True)
class Mentor:
    code: str  # Name of the knowledge_base document.
    hints: tuple[str, str, str]  # One per hint level; ideas only, never the commands that pass a checkpoint.
    hints_ar: tuple[str, str, str]  # The same hints, for questions in Arabic.
    checkpoints_ar: dict[str, str]  # What each checkpoint requires; the English text is in the document.
    topics: tuple[Topic, ...]  # Reviewed concept answers; the first match is used.
    solution: re.Pattern  # A model reply that matches is not shown.
    outputs: dict[str, str] = field(default_factory=dict)  # A file that belongs to one checkpoint only.

    @property
    def knowledge(self) -> str:
        return " ".join(self.hints)

    @cached_property
    def checkpoints(self) -> dict[str, str]:
        document = (DOCS / f"{self.code}.md").read_text(encoding="utf-8")
        return {line[:2]: line for line in re.findall(r"^[A-Z]\d checks .+$", document, re.MULTILINE)}

    def hint(self, level: int, question: str) -> str:
        return (self.hints_ar if ARABIC.search(question) else self.hints)[level - 1]

    def explain_topic(self, question: str) -> str | None:
        """Reviewed text for a common concept question, or None to let the model answer."""
        topic = next((topic for topic in self.topics if topic.pattern.search(question)), None)
        return topic and (topic.ar if ARABIC.search(question) else topic.en)

    def explain_checkpoint(self, level: int, question: str) -> str | None:
        """Reviewed text for a question that names a checkpoint: the small model mixes them up."""
        names = re.sub(r"\btask\s+(?=\d)", "task", question.lower())
        found = [*CHECKPOINT.findall(question), *(s for name, s in self.outputs.items() if name in names)]
        stages = sorted({stage.upper() for stage in found})
        if ARABIC.search(question):
            lines = [f"المرحلة {s}: {self.checkpoints_ar[s]}" for s in stages if s in self.checkpoints_ar]
        else:
            lines = [self.checkpoints[s] for s in stages if s in self.checkpoints]
        return "\n".join([*lines, self.hint(level, question)]) if lines else None

    def accepts_question(self, text: str) -> bool:
        """Whether the model may answer. In Arabic it is often wrong, so reviewed text is used instead."""
        return ASKS_FOR_ANSWER.search(text) is None and ARABIC.search(text) is None

    def accepts_reply(self, text: str) -> bool:
        return self.solution.search(text) is None and FOREIGN_LETTER.search(text) is None


_UNI05_NAMES = ("lab5", "section", "student-list", "new.file", "my-archive")

MENTORS = {  # By challenge title, like the other mentored challenges.
    labs.UNI02.title: Mentor(
        code="UNI-02",
        hints=(
            "Work out where you are in the directory tree before you change anything, then look at what is already there.",
            "Copying, renaming and deleting affect a file differently. Before each check, list the directory and "
            "compare what exists with what the checkpoint describes.",
            "Take the first pending checkpoint only. Decide which single file operation leads from the current state "
            "to the described one, read that command's manual page, then list the directory to confirm the result.",
        ),
        hints_ar=(
            "اعرف أولاً مكانك داخل شجرة المجلدات قبل أي تغيير، ثم انظر إلى الملفات الموجودة.",
            "النسخ وإعادة التسمية والحذف عمليات مختلفة. قبل كل فحص، اعرض محتوى المجلد وقارنه بما تطلبه المرحلة.",
            "ركّز على أول مرحلة لم تنجح فقط. حدّد العملية الواحدة التي تنقلك من الوضع الحالي إلى الوضع المطلوب، واقرأ صفحة المساعدة للأمر الذي تختاره، ثم اعرض محتوى المجلد للتأكد.",
        ),
        checkpoints_ar={
            "E2": "يجب أن يوجد الملف me.txt داخل مجلد اللاب، وأن يحتوي على نص.",
            "E3": "يجب أن يوجد ملف ثانٍ اسمه mycopy.txt بنفس محتوى me.txt تماماً، مع بقاء الملف الأصلي.",
            "E4": "يجب أن يصبح اسم الملف الثاني newcopy.txt، وألا يبقى ملف بالاسم القديم mycopy.txt.",
            "E5": "يجب أن يختفي الملف الأصلي me.txt، وأن يبقى الملف newcopy.txt.",
            "E6": "يجب أن يختفي مجلد اللاب Lab2 نفسه، مع بقاء المجلد الذي كان بداخله.",
        },
        topics=mentor_topics.UNI02,
        solution=_any(file_commands("me.txt", "mycopy", "newcopy", "lab2", "assignment")),
    ),
    labs.UNI05.title: Mentor(
        code="UNI-05",
        hints=(
            "Draw the directory tree the checkpoint describes, mark where you are now, and compare it with what is "
            "really there.",
            "Decide whether the step should leave the original in place, move it, or replace it with another form. "
            "An archive keeps the originals, while compressing a file replaces it.",
            "Take the first pending checkpoint only. Write down the path of the source and of the destination as seen "
            "from the directory you are in, check the command's manual page for the option you need, then list both "
            "places.",
        ),
        hints_ar=(
            "ارسم شجرة المجلدات التي تطلبها المرحلة، وحدّد مكانك الحالي فيها، ثم قارنها بالموجود فعلاً.",
            "حدّد هل تُبقي الخطوة الملف الأصلي مكانه، أم تنقله، أم تستبدله بشكل آخر. الأرشيف يُبقي الملفات الأصلية، أما الضغط فيستبدل الملف.",
            "ركّز على أول مرحلة لم تنجح فقط. اكتب مسار المصدر ومسار الهدف كما يظهران من مكانك الحالي، وابحث في صفحة المساعدة عن الخيار الذي تحتاجه، ثم اعرض محتوى المكانين.",
        ),
        checkpoints_ar={
            "E1": "يجب أن يوجد المجلد lab5 داخل Documents، وبداخله المجلدان section1 وsection2.",
            "E2": "يجب أن يوجد الملف student-list داخل section1، وأن يحتوي على الأسماء الثلاثة.",
            "E3": "يجب أن يوجد الملف student-list بنفس المحتوى في section1 وفي section2 معاً.",
            "E4": "يجب أن ينتقل student-list من section1 إلى lab5 باسم new.file، وأن يصبح section1 فارغاً، وأن تبقى النسخة الموجودة في section2.",
            "E5": "يجب أن يوجد الملف new.file1 داخل lab5، وفيه اسمك وعمرك.",
            "E6": "يجب أن يحتوي الأرشيف my-archive.tar على new.file وnew.file1 فقط، بدون تغيير في محتواهما.",
            "E7": "يجب أن يحل الملف المضغوط new.file.gz محل new.file، بنفس المحتوى.",
            "E8": "يجب أن يعود new.file بمحتواه الأصلي، وأن يختفي new.file.gz.",
        },
        topics=mentor_topics.UNI05,
        solution=_any(file_commands(*_UNI05_NAMES), archive_commands(*_UNI05_NAMES)),
        outputs={"my-archive": "E6", "new.file.gz": "E7"},
    ),
    labs.UNI10.title: Mentor(
        code="UNI-10",
        hints=(
            "Compare the wanted output with the input file. Ask whether whole lines, parts of each line, or single "
            "characters were kept or changed.",
            "Lines can be chosen from the start or the end of a file. Parts of a line can be chosen by character "
            "position or by the field between two separators. Decide which one matches the output you need.",
            "Take the first pending checkpoint only. Name the separator or the positions you see in the wanted output, "
            "find the matching option in the filter's manual page, and look at the result on screen before you save it.",
        ),
        hints_ar=(
            "قارن الناتج المطلوب بالملف الأصلي. هل بقيت أسطر كاملة، أم أجزاء من كل سطر، أم تغيّرت حروف منفردة؟",
            "يمكن اختيار الأسطر من بداية الملف أو من نهايته. ويمكن اختيار جزء من السطر حسب موقع الحروف، أو حسب الحقل الموجود بين فاصلين. حدّد أيها يناسب الناتج المطلوب.",
            "ركّز على أول مرحلة لم تنجح فقط. حدّد الفاصل أو المواقع التي تراها في الناتج المطلوب، وابحث عن الخيار المناسب في صفحة المساعدة، ثم راجع الناتج على الشاشة قبل حفظه.",
        ),
        checkpoints_ar={
            "E1": "يجب أن يوجد الملفان group1.txt وgroup2.txt على Desktop، بنفس النص المعروض في الصفحة تماماً.",
            "E2": "يجب أن يحتوي task4.txt على الأسطر المطلوبة من بداية group2.txt، وtask5.txt على الأسطر المطلوبة من نهايته.",
            "E3": "يجب أن يحتوي task6.txt على نفس مواقع الحروف من كل سطر في group2.txt.",
            "E4": "يجب أن يحتوي task7.txt على جزأين منفصلين من كل سطر في group1.txt، بجانب بعضهما.",
            "E5": "يجب أن يحتوي task8.txt على حقلين من كل سطر في group1.txt، مع الفاصل بينهما.",
            "E6": "يجب أن يحتوي task9.txt على العمود الثالث فقط من group1.txt.",
            "E7": "يجب أن يحتوي group3.txt على أول سطرين فقط من group1.txt.",
            "E8": "يجب أن يحتوي group1up.txt على نص group1.txt بعد تحويل الحروف الصغيرة إلى كبيرة.",
            "E9": "يجب أن يحتوي group2new.txt على نص group2.txt بعد استبدال كل مسافة بشرطة سفلية. الملف الذي لا يحتوي على مسافات يبقى كما هو.",
        },
        topics=mentor_topics.UNI10,
        solution=_any(FILTER_COMMANDS, writes_to("group", "task")),
        outputs={"task4": "E2", "task5": "E2", "task6": "E3", "task7": "E4", "task8": "E5", "task9": "E6", "group3": "E7", "group1up": "E8", "group2new": "E9"},
    ),
    labs.UNI11.title: Mentor(
        code="UNI-11",
        hints=(
            "Write the steps of the script in plain words first: what it prints, what it reads, and what it must "
            "produce at the end.",
            "Test one step at a time. Print the value you have just read before you use it, so that you know which "
            "step goes wrong.",
            "Take the first pending checkpoint only. Run your script with two different inputs and compare the results "
            "with what you work out by hand. An answer that never changes means that the input is not used.",
        ),
        hints_ar=(
            "اكتب خطوات السكربت بالكلمات أولاً: ماذا يطبع، وماذا يقرأ، وما الناتج المطلوب في النهاية.",
            "جرّب خطوة واحدة كل مرة. اطبع القيمة التي قرأتها قبل أن تستخدمها، حتى تعرف أين الخطأ.",
            "ركّز على أول مرحلة لم تنجح فقط. شغّل السكربت بقيمتين مختلفتين، وقارن الناتج بما تحسبه بيدك. إذا لم يتغيّر الناتج أبداً، فالسكربت لا يستخدم القيمة المدخلة.",
        ),
        checkpoints_ar={
            "E1": "يجب أن يوجد الملف Family في مجلدك الرئيسي، بنفس البيانات المعروضة في الصفحة.",
            "E2": "يجب أن يطبع Ffile.sh السؤال الأول ويقرأ الوظيفة، ثم يطبع السؤال الثاني ويقرأ اسم الملف.",
            "E3": "يجب أن يطبع Ffile.sh أعمار الأشخاص الذين تطابق وظيفتهم الوظيفة المدخلة فقط، بدون الأسماء.",
            "E4": "يجب أن يطبع factorial.sh مضروب الرقم المكتوب بعد اسم السكربت عند تشغيله، وأن يكون آخر رقم يطبعه.",
            "E5": "يجب أن يطلب factorial.sh الرقم من المستخدم ويقرأه إذا شُغّل بدون رقم بعد اسمه.",
        },
        topics=mentor_topics.UNI11,
        solution=_any(SCRIPT_CODE, FILTER_COMMANDS, writes_to("family", "ffile", "factorial")),
    ),
}
BY_CODE = {mentor.code: mentor for mentor in MENTORS.values()}

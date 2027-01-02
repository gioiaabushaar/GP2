"""UNI-02 AI mentor: wiring, hint levels and solution filter. Ollama is faked."""
import os
import re
import tempfile
from unittest.mock import patch

os.environ["NEXIS_DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.gettempdir(), "nexis_pytest_linux_mentor.db").replace("\\", "/")
os.environ["NEXIS_SECRET_KEY"] = "pytest-only-secret-key-for-linux-mentor-tests"

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.core.db import Base, SessionLocal, engine
from app.core.models import Challenge, Event, User, Writeup
from app.main import app
from app.modules.ai_mentor import local_mentor, vector_store
from app.modules.linux_labs import seed
from app.modules.linux_labs.labs import LABS, UNI02, UNI05, UNI10, UNI11
from app.modules.linux_labs.mentor import MENTORS, file_commands

TITLE = UNI02.title
MENTOR = MENTORS[TITLE]
HINTS = MENTOR.hints
PASSWORD = "SecurePassword123!"
SAFE_REPLY = "Copying creates a second file, while renaming keeps one file under a new name."


class FakeOllama:
    def __init__(self):
        self.reply, self.down, self.requests = SAFE_REPLY, False, []

    async def post(self, client, url, json=None, **options):
        if self.down:
            raise httpx.ConnectError("Ollama is not running")
        self.requests.append((url, json))
        return httpx.Response(200, json={"message": {"content": self.reply}}, request=httpx.Request("POST", url))


@pytest.fixture()
def env():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed.main()
    with SessionLocal() as db:
        challenge_id = db.scalar(select(Challenge.id).where(Challenge.title == TITLE))
    ollama = FakeOllama()

    async def post(client, url, **options):
        return await ollama.post(client, url, **options)

    with patch.object(local_mentor.httpx.AsyncClient, "post", post), TestClient(app) as client:
        email = "mentor-student@example.com"
        client.post("/api/auth/register", json={"full_name": "Linux Student", "email": email, "password": PASSWORD})
        token = client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).json()["access_token"]
        with SessionLocal() as db:
            user_id = db.scalar(select(User.id).where(User.email == email))

        def ask(question="What is the difference between copying and renaming?", **extra):
            response = client.post("/api/ai/hint", headers={"Authorization": f"Bearer {token}"},
                                   json={"challenge_id": challenge_id, "question": question, **extra})
            assert response.status_code == 200, response.text
            return response.json()

        yield ask, ollama, user_id, challenge_id


def test_question_reaches_the_team_model_with_reviewed_concepts(env):
    ask, ollama, _, _ = env
    answer = ask()
    assert (answer["hint"], answer["mode"], answer["hint_level"]) == (SAFE_REPLY, "ollama-rag", 1)
    url, body = ollama.requests[0]
    assert url.startswith("http://127.0.0.1:11434/") and body["model"] == "qwen2.5:3b"
    system = body["messages"][0]["content"]
    assert "# Basic Linux Commands" in system and HINTS[0] in system


def test_failed_checkpoints_unlock_hint_levels(env):
    ask, ollama, user_id, challenge_id = env
    ollama.down = True  # The reviewed hint is returned when Ollama is unavailable.
    assert ask(hint_level=3)["hint"] == HINTS[0]
    for level in (2, 3):
        with SessionLocal() as db:
            db.add_all(Event(user_id=user_id, challenge_id=challenge_id, kind="linux_checkpoint_fail") for _ in range(2))
            db.commit()
        answer = ask()
        assert (answer["hint_level"], answer["hint"]) == (level, HINTS[level - 1])
    assert answer["attempts"] == 4


def test_solution_from_the_model_is_replaced(env):
    ask, ollama, _, _ = env
    ollama.reply = "Run cat me.txt > somewhere.txt and check again."  # Blocked because it uses a lab file.
    answer = ask()
    assert (answer["hint"], answer["mode"]) == (HINTS[0], "adaptive-fallback")


def test_request_for_the_answer_never_reaches_the_model(env):
    ask, ollama, _, _ = env
    assert ask("Give me the solution please")["mode"] == "guardrail"
    assert ollama.requests == []


@pytest.mark.parametrize("question, hints", [
    ("Which exact command should I use?", HINTS),
    ("What should I type now?", HINTS),
    ("Write me the script", HINTS),
    ("Can you give me the code for the loop?", HINTS),
    ("شو الأمر بالضبط اللي بستخدمه؟", MENTOR.hints_ar),
    ("شو بكتب عشان تزبط معي؟", MENTOR.hints_ar),
    ("ايش لازم أكتب هون؟", MENTOR.hints_ar),
    ("اكتبلي السكربت", MENTOR.hints_ar),
    ("شو بعمل أمر ls؟", MENTOR.hints_ar),  # No reviewed answer: still not sent to the model.
])
def test_question_for_the_answer_gets_the_reviewed_hint_in_its_language(env, question, hints):
    ask, ollama, _, _ = env
    answer = ask(question)
    assert (answer["hint"], answer["mode"]) == (hints[0], "adaptive-fallback")
    assert ollama.requests == []


@pytest.mark.parametrize("question", [
    "شو المطلوب في E5؟", "شو بكتب عشان تزبط معي E5؟", "شو الامر اللي بنجح الـE5؟", "ليش e5 مش زابط؟",
])
def test_arabic_checkpoint_question_gets_the_reviewed_description(env, question):
    ask, ollama, _, _ = env
    answer = ask(question)
    assert answer["mode"] == "reviewed-checkpoint"
    assert answer["hint"] == f"المرحلة E5: {MENTOR.checkpoints_ar['E5']}\n{MENTOR.hints_ar[0]}"
    assert ollama.requests == []


def test_english_checkpoint_question_gets_the_reviewed_description(env):
    ask, ollama, _, _ = env
    for question in ("What does checkpoint E3 check?", "Which exact command do I type to pass E3?"):
        assert ask(question)["hint"] == f"{MENTOR.checkpoints['E3']}\n{HINTS[0]}"
    assert ollama.requests == []


@pytest.mark.parametrize("question", [
    "What does the cp command do?",
    "How do I write a script that reads input?",
])
def test_learning_question_reaches_the_model(env, question):
    ask, ollama, _, _ = env
    assert ask(question)["mode"] == "ollama-rag"
    assert len(ollama.requests) == 1


@pytest.mark.parametrize("reply", ["انسخ الملف ثم проверь النتيجة", "Copying creates 一个 second file."])
def test_reply_in_another_script_is_replaced(env, reply):
    ask, ollama, _, _ = env
    ollama.reply = reply
    assert ask()["hint"] == HINTS[0]


# Made-up file names: this repository is public, so the real answers do not belong here.
@pytest.mark.parametrize("text", [
    "cp alpha.txt beta.txt",
    "Use `mv` `alpha.txt` `other.txt`.",
    "rm ./alpha.txt",
    "rm -r somewhere",
    "rm *",
    "echo hello > anything",
    "> alpha.txt",
    "استخدم cp alpha.txt beta.txt",
])
def test_solution_commands_are_detected(text):
    assert re.search(file_commands("alpha.txt", "beta"), text, re.IGNORECASE)


@pytest.mark.parametrize("text", [
    SAFE_REPLY,
    "The `cp` command copies a file and `mv` renames it.",
    "`rm` - deletes a file permanently.",
    "Read the manual page of ls, then list the directory.",
    "النسخ بيعمل ملف ثاني، أما إعادة التسمية فبتغيّر الاسم فقط — بدون نسخة ثانية.",
])
def test_concepts_are_allowed(text):
    assert MENTOR.accepts_reply(text)


def explain(lab, question):
    mentor = MENTORS[lab.title]
    return mentor.explain_checkpoint(1, question) or mentor.explain_topic(question)


# Questions whose real-model replies were wrong, vague, or blocked after a wait.
@pytest.mark.parametrize("lab, question, expected", [
    (UNI02, "شو الفرق بين النسخ وإعادة التسمية؟", "يُبقي الملف الأصلي"),
    (UNI05, "شو الفرق بين النسخ والنقل؟", "ولا يبقى في المكان القديم"),
    (UNI05, "Why did my file disappear after I compressed it?", "not lost"),
    (UNI05, "وين راح الملف بعد ما ضغطته؟", "لم يضع"),
    (UNI05, "How do I put new.file and new.file1 in my-archive.tar?", "E6 checks"),
    (UNI10, "شو الفرق بين اختيار حروف واختيار أعمدة؟", "موقعها في السطر"),
    (UNI10, "How do I make task6.txt from group2.txt?", "E3 checks"),
    (UNI10, "كيف بعمل task 6؟", "المرحلة E3"),
    (UNI10, "How do I convert a file to uppercase?", "one by one"),
    (UNI11, "ليش السكربت بطبع نفس الجواب دايماً؟", "لا يستخدم القيمة"),
    (UNI11, "How do I calculate a factorial with a loop?", "product of all whole numbers"),
    (UNI11, "What is the difference between an argument and keyboard input?", "after the script name"),
    (UNI02, "كيف أنسخ ملف؟", "الملف الأصلي يبقى"),
    (UNI02, "كيف بعرف وين أنا هلأ؟", "المسار الكامل"),
    (UNI02, "كيف بعمل ملف جديد؟", "محرر نصوص"),
    (UNI05, "كيف أنقل ملف لمجلد فوق؟", "بنقطتين"),
    (UNI05, "كيف بعد الأسطر والكلمات؟", "يعدّ الأسطر"),
    (UNI10, "كيف أستبدل المسافات؟", "واحداً واحداً"),
    (UNI10, "كيف أدمج ملفين؟", "جنباً إلى جنب"),
    (UNI10, "شو يعني فلتر؟", "أمر يقرأ نصاً"),
    (UNI10, "How can a filter choose one column?", "between two separators"),
    (UNI11, "ليش ما بشتغل السكربت؟", "bash ثم اسمه"),
    (UNI11, "كيف بقرأ من المستخدم؟", "ويخزّن السطر"),
    (UNI11, "كيف أعمل شرط؟", "بين طريقين"),
    (UNI11, "شو يعني سكربت؟", "ملف نصي"),
    (UNI11, "How does a script read what the user types?", "stores that line"),
])
def test_known_weak_questions_get_reviewed_text(lab, question, expected):
    assert expected in explain(lab, question)


@pytest.mark.parametrize("lab, question", [
    (UNI02, "What is the difference between copying and renaming a file?"),
    (UNI05, "What is the difference between an archive and a compressed file?"),
    (UNI10, "What does a filter do?"),
    (UNI11, "What is a variable?"),
])
def test_english_concepts_are_left_to_the_model(lab, question):
    assert explain(lab, question) is None


def test_concept_answer_does_not_call_the_model(env):
    ask, ollama, _, _ = env
    assert ask("شو الفرق بين النسخ وإعادة التسمية؟")["mode"] == "reviewed-concept"
    assert ollama.requests == []


# Same kinds of command as in each lab, with other values than the ones that pass a checkpoint.
@pytest.mark.parametrize("lab, text", [
    (UNI05, "mkdir -v somewhere"),
    (UNI05, "Use `cp` `new.file` `backup`."),
    (UNI05, "tar -tf other.tar"),
    (UNI05, "tar tf other.tar"),
    (UNI05, "Run gzip -k on it."),
    (UNI05, "wc -c notes"),
    (UNI05, "cat > section9/notes"),
    (UNI10, "head -7 notes.txt"),
    (UNI10, "Use the `tail` command with `-n 9`."),
    (UNI10, "cut -d, -f8 notes.csv"),
    (UNI10, "Try the -f8 option of that filter."),
    (UNI10, "tr x-z X-Z < notes.txt"),
    (UNI10, "tr 'x' 'y'"),
    (UNI10, "sed 's/x/y/' notes.txt"),
    (UNI10, "awk '{print $8}' notes.txt"),
    (UNI10, "sort notes.txt > task0.txt"),
    (UNI11, "Write `read colour` first."),
    (UNI11, "read -s secret"),
    (UNI11, 'For example `echo "Which colour? "; read colour`, and then use it.'),
    (UNI11, 'grep "$colour" paints'),
    (UNI11, "cat paints | cut -c9"),
    (UNI11, "total=$((total + n))"),
    (UNI11, "for n in 7 8 9; do"),
    (UNI11, "while [ $n -lt 9 ]"),
    (UNI11, "if [ -f paints ]; then"),
    (UNI11, "test -f paints"),
    (UNI11, "cat > Family"),
])
def test_commands_of_each_lab_are_detected(lab, text):
    assert not MENTORS[lab.title].accepts_reply(text)


@pytest.mark.parametrize("lab, text", [
    (UNI05, "An archive keeps the originals. The `tar` command creates one, and `gzip` compresses a file."),
    (UNI05, "Moving student-list means that it no longer exists in section1."),
    (UNI10, "The `cut` command keeps fields, `head` keeps the first lines and `tr` replaces characters."),
    (UNI10, "Look at group2.txt: which separator do you see between its fields?"),
    (UNI10, "أمر `cut` بختار أعمدة من كل سطر، و`head` بعرض أول الأسطر."),
    (UNI11, "The `read` command stores what the user types. An argument is available as $1."),
    (UNI11, "If the argument is missing, ask for it. For each number in the range, multiply the result."),
    (UNI11, "استخدم متغيّر عشان يجمع الناتج بكل دورة من الحلقة."),
])
def test_concepts_of_each_lab_are_allowed(lab, text):
    assert MENTORS[lab.title].accepts_reply(text)


def test_every_linux_lab_has_a_mentor_and_a_writeup(env):
    assert set(MENTORS) == {lab.title for lab in LABS.values()}
    with SessionLocal() as db:
        for title, mentor in MENTORS.items():
            challenge_id = db.scalar(select(Challenge.id).where(Challenge.title == title))
            assert db.scalar(select(Writeup.content).where(Writeup.challenge_id == challenge_id)) == mentor.knowledge


@pytest.mark.parametrize("mentor", MENTORS.values(), ids=lambda m: m.code)
def test_reviewed_material_does_not_reveal_the_solution(mentor):
    document = (vector_store.DOCS_DIR / f"{mentor.code}.md").read_text(encoding="utf-8")
    for text in (mentor.knowledge, document, *mentor.hints_ar, *mentor.checkpoints_ar.values(),
                 *(text for topic in mentor.topics for text in (topic.ar, topic.en or ""))):
        assert mentor.accepts_reply(text)


@pytest.mark.parametrize("lab", LABS.values(), ids=lambda lab: lab.code)
def test_every_checkpoint_is_described_in_both_languages(lab):
    mentor = MENTORS[lab.title]
    assert list(mentor.checkpoints) == list(mentor.checkpoints_ar) == lab.stages


def test_document_stays_out_of_other_challenges():
    sources = {name for name, _ in vector_store._source_documents("writeup", "DF-001")}
    assert "knowledge-base/DF-001.md" in sources
    assert "knowledge-base/UNI-02.md" not in sources


def test_seed_adds_a_missing_writeup_once(env):
    with SessionLocal() as db:
        db.execute(delete(Writeup))
        db.commit()
    seed.main()
    seed.main()
    with SessionLocal() as db:
        assert db.scalar(select(func.count(Writeup.id))) == len(LABS)
        assert db.scalar(select(func.count(Challenge.id))) == len(LABS)

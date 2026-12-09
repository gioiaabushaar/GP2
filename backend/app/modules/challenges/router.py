from typing import Literal
from fastapi import APIRouter, Depends, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.models import Challenge, Submission, Writeup, Event, User
from app.core.security import current_user, instructor, hash_password, verify_password
from app.modules.challenges.models import ChallengeEvidence

router = APIRouter(tags=["Sura | Challenges & Flags"])

# Fixed lists so every challenge is classified the same way (FR3 / FR11).
Category = Literal["Web", "Network", "Forensics", "Cryptography", "Reverse Engineering", "Assembly"]
Difficulty = Literal["Easy", "Medium", "Hard"]
DEFAULT_POINTS = {"Easy": 100, "Medium": 200, "Hard": 300}
FLAG_FORMAT = r"^NEXIS\{[^{}\s]{3,200}\}$"  # e.g. NEXIS{caesar_shift_3}


class ChallengeCreate(BaseModel):
    model_config = {"json_schema_extra": {"examples": [{
        "title": "Caesar Cipher Breaker",
        "description": "Recover the hidden message that was encrypted with a simple letter shift.",
        "category": "Cryptography",
        "difficulty": "Easy",
        "points": 150,
        "flag": "NEXIS{caesar_shift_3}",
        "writeup": "A Caesar cipher shifts every letter by the same amount. Trying all 25 shifts reveals the message.",
    }]}}
    title: str = Field(min_length=3, max_length=150)
    description: str = Field(min_length=10)
    category: Category
    difficulty: Difficulty
    points: int | None = Field(default=None, ge=10, le=2000, description="Leave empty to use the default for the difficulty: Easy 100, Medium 200, Hard 300.")
    flag: str = Field(pattern=FLAG_FORMAT, description="Must look like NEXIS{...} with no spaces.")
    writeup: str = Field(min_length=20, description="Reference solution used by the AI mentor for hints. Never shown to students.")


class FlagSubmit(BaseModel):
    model_config = {"json_schema_extra": {"examples": [{"flag": "NEXIS{caesar_shift_3}"}]}}
    flag: str = Field(min_length=1, max_length=300)


def public_challenge(c: Challenge, solved: bool | None = None):
    data = {"id": c.id, "title": c.title, "description": c.description, "category": c.category, "difficulty": c.difficulty, "points": c.points}
    if solved is not None:
        data["solved"] = solved
    return data


def solved_ids(db: Session, user_id: int) -> set[int]:
    q = select(Submission.challenge_id).where(Submission.user_id == user_id, Submission.success.is_(True)).distinct()
    return set(db.scalars(q).all())


def total_score(db: Session, user_id: int) -> int:
    # Each solved challenge counts once, however many times its flag was sent.
    ids = select(Submission.challenge_id).where(Submission.user_id == user_id, Submission.success.is_(True)).distinct()
    return db.scalar(select(func.coalesce(func.sum(Challenge.points), 0)).where(Challenge.id.in_(ids))) or 0


@router.get("")
def list_challenges(category: Category | None = None, difficulty: Difficulty | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = select(Challenge).where(Challenge.active.is_(True))
    if category:
        q = q.where(Challenge.category == category)
    if difficulty:
        q = q.where(Challenge.difficulty == difficulty)
    done = solved_ids(db, user.id)
    return [public_challenge(c, c.id in done) for c in db.scalars(q.order_by(Challenge.id)).all()]


# Fixed paths must be declared before "/{challenge_id}", or FastAPI would treat "my-score" as an id.
@router.get("/my-score")
def my_score(db: Session = Depends(get_db), user: User = Depends(current_user)):
    first_solve = (select(Submission.challenge_id, func.min(Submission.submitted_at).label("solved_at"))
                   .where(Submission.user_id == user.id, Submission.success.is_(True))
                   .group_by(Submission.challenge_id).subquery())
    rows = db.execute(select(Challenge.id, Challenge.title, Challenge.points, first_solve.c.solved_at)
                      .join(first_solve, first_solve.c.challenge_id == Challenge.id)
                      .order_by(first_solve.c.solved_at)).all()
    solved = [{"challenge_id": r.id, "title": r.title, "points": r.points, "solved_at": r.solved_at} for r in rows]
    return {"user_id": user.id, "total_score": sum(s["points"] for s in solved), "solved_count": len(solved), "solved": solved}


@router.get("/last-opened")
def last_opened(db: Session = Depends(get_db), user: User = Depends(current_user)):
    # Read from the activity log (every challenge page view is a "challenge_view" event).
    q = select(Event.challenge_id).where(Event.user_id == user.id, Event.kind == "challenge_view")
    return {"challenge_id": db.scalar(q.order_by(Event.id.desc()).limit(1))}


@router.get("/leaderboard")
def leaderboard(db: Session = Depends(get_db), user: User = Depends(instructor)):
    solved = select(Submission.user_id, Submission.challenge_id).where(Submission.success.is_(True)).distinct().subquery()
    score = func.coalesce(func.sum(Challenge.points), 0).label("total_score")
    rows = db.execute(select(User.id, User.full_name, score, func.count(Challenge.id).label("solved_count"))
                      .select_from(User)
                      .outerjoin(solved, solved.c.user_id == User.id)
                      .outerjoin(Challenge, Challenge.id == solved.c.challenge_id)
                      .where(User.role == "student")
                      .group_by(User.id, User.full_name)
                      .order_by(desc("total_score"), User.full_name)).all()
    return [{"rank": i, "user_id": r.id, "full_name": r.full_name, "total_score": r.total_score, "solved_count": r.solved_count} for i, r in enumerate(rows, start=1)]


# ---------- Screenshot evidence ----------
# For steps that do not end in a flag, the student uploads a screenshot and an instructor reviews it.
# Accepting it stores a successful Submission, so the points are counted exactly like a correct flag.

MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_SIGNATURES = [(b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg")]


def _image_type(data: bytes) -> str | None:
    """The real image type from the file's first bytes, never from its name or the browser's claim."""
    for magic, kind in IMAGE_SIGNATURES:
        if data.startswith(magic):
            return kind
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _evidence_view(e: ChallengeEvidence, student: User | None = None, challenge_title: str | None = None) -> dict:
    data = {"id": e.id, "challenge_id": e.challenge_id, "filename": e.filename, "size_bytes": e.size_bytes,
            "note": e.note, "status": e.status, "feedback": e.feedback, "created_at": e.created_at,
            "reviewed_at": e.reviewed_at}
    if student:
        data["student"] = {"id": student.id, "full_name": student.full_name, "email": student.email}
    if challenge_title is not None:
        data["challenge_title"] = challenge_title
    return data


class EvidenceReview(BaseModel):
    decision: Literal["accepted", "rejected"]
    feedback: str = Field(default="", max_length=1000)


@router.get("/evidence")
def evidence_queue(status: Literal["pending", "accepted", "rejected"] | None = None, db: Session = Depends(get_db), user: User = Depends(instructor)):
    q = (select(ChallengeEvidence, User, Challenge.title)
         .join(User, User.id == ChallengeEvidence.user_id)
         .join(Challenge, Challenge.id == ChallengeEvidence.challenge_id))
    if status:
        q = q.where(ChallengeEvidence.status == status)
    rows = db.execute(q.order_by(ChallengeEvidence.id.desc()).limit(300)).all()
    return [_evidence_view(e, student, title) for e, student, title in rows]


@router.get("/evidence/{evidence_id}/image")
def evidence_image(evidence_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    e = db.get(ChallengeEvidence, evidence_id)
    if not e or (e.user_id != user.id and user.role != "instructor"):
        raise HTTPException(404, "Screenshot not found")
    return Response(content=e.data, media_type=e.content_type,
                    headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store",
                             "Content-Disposition": "inline"})


@router.post("/evidence/{evidence_id}/review")
def review_evidence(evidence_id: int, data: EvidenceReview, db: Session = Depends(get_db), user: User = Depends(instructor)):
    e = db.get(ChallengeEvidence, evidence_id)
    if not e:
        raise HTTPException(404, "Screenshot not found")
    e.status, e.feedback = data.decision, data.feedback.strip()
    e.reviewed_by, e.reviewed_at = user.id, func.now()
    if data.decision == "accepted" and e.challenge_id not in solved_ids(db, e.user_id):
        db.add(Submission(user_id=e.user_id, challenge_id=e.challenge_id, success=True))
        db.add(Event(user_id=e.user_id, challenge_id=e.challenge_id, kind="evidence_accepted"))
    db.commit()
    db.refresh(e)
    return _evidence_view(e)


@router.post("/{challenge_id}/evidence", status_code=201)
async def upload_evidence(challenge_id: int, file: UploadFile, note: str = Form(default="", max_length=1000),
                          db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = db.get(Challenge, challenge_id)
    if not c or not c.active:
        raise HTTPException(404, "Challenge not found")
    content = await file.read(MAX_IMAGE_BYTES + 1)
    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "The screenshot is larger than 5 MB")
    kind = _image_type(content)
    if not kind:
        raise HTTPException(415, "Only PNG, JPEG or WebP screenshots are accepted")
    name = (file.filename or "screenshot").replace("/", "_").replace("\\", "_")[-200:]
    e = ChallengeEvidence(user_id=user.id, challenge_id=c.id, filename=name, content_type=kind,
                          size_bytes=len(content), data=content, note=note.strip())
    db.add(e)
    db.add(Event(user_id=user.id, challenge_id=c.id, kind="evidence_uploaded"))
    db.commit()
    db.refresh(e)
    return _evidence_view(e)


@router.get("/{challenge_id}/evidence")
def my_evidence(challenge_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = select(ChallengeEvidence).where(ChallengeEvidence.challenge_id == challenge_id, ChallengeEvidence.user_id == user.id)
    return [_evidence_view(e) for e in db.scalars(q.order_by(ChallengeEvidence.id.desc())).all()]


@router.get("/{challenge_id}")
def get_challenge(challenge_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = db.get(Challenge, challenge_id)
    if not c or not c.active:
        raise HTTPException(404, "Challenge not found")
    db.add(Event(user_id=user.id, challenge_id=c.id, kind="challenge_view"))
    db.commit()
    return public_challenge(c, c.id in solved_ids(db, user.id))


@router.post("", status_code=201)
def create_challenge(data: ChallengeCreate, db: Session = Depends(get_db), user: User = Depends(instructor)):
    title = data.title.strip()
    if db.scalar(select(Challenge).where(func.lower(Challenge.title) == title.lower())):
        raise HTTPException(409, "A challenge with this title already exists")
    points = data.points if data.points is not None else DEFAULT_POINTS[data.difficulty]
    # Only a hash of the flag is stored, like a password, so a database leak does not reveal answers.
    c = Challenge(title=title, description=data.description, category=data.category, difficulty=data.difficulty, points=points, flag_hash=hash_password(data.flag))
    db.add(c)
    db.flush()
    db.add(Writeup(challenge_id=c.id, content=data.writeup, source="Instructor-created content"))
    db.commit()
    db.refresh(c)
    return public_challenge(c)


@router.post("/{challenge_id}/submit")
def submit_flag(challenge_id: int, data: FlagSubmit, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = db.get(Challenge, challenge_id)
    if not c or not c.active:
        raise HTTPException(404, "Challenge not found")
    correct = verify_password(data.flag.strip(), c.flag_hash)
    attempts = db.scalar(select(func.count(Submission.id)).where(Submission.user_id == user.id, Submission.challenge_id == c.id)) or 0

    if c.id in solved_ids(db, user.id):
        # Already solved: answer, but do not store another attempt or give points twice.
        return {"correct": correct, "already_solved": True, "points_awarded": 0, "total_score": total_score(db, user.id),
                "attempt_number": attempts, "message": "You already solved this challenge. No extra points."}

    db.add(Submission(user_id=user.id, challenge_id=c.id, success=correct))
    db.add(Event(user_id=user.id, challenge_id=c.id, kind="flag_correct" if correct else "flag_wrong"))
    db.commit()
    awarded = c.points if correct else 0
    return {"correct": correct, "already_solved": False, "points_awarded": awarded, "total_score": total_score(db, user.id),
            "attempt_number": attempts + 1, "message": f"Correct flag! +{awarded} points" if correct else "Incorrect flag. Try again."}

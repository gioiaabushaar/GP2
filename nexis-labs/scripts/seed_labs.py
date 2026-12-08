"""Seed the 8 labs into the NEXIS database as Challenge + Writeup rows.
Run from the full backend (so `app.core` imports resolve):
    python scripts/seed_labs.py
Reads labs.json next to the repo root and each lab's solution.md as the writeup.

NOTE on flag storage: this stores sha256(flag) in Challenge.flag_hash. If the
challenges module verifies flags differently (e.g. the pwdlib hasher), replace
`hash_flag` below with that module's function so submissions validate.
"""
import json, hashlib, pathlib
from sqlalchemy import select
from app.core.db import SessionLocal, Base, engine
from app.core.models import Challenge, Writeup

ROOT = pathlib.Path(__file__).resolve().parent.parent

def hash_flag(flag: str) -> str:
    return hashlib.sha256(flag.encode()).hexdigest()

def main():
    Base.metadata.create_all(bind=engine)
    data = json.loads((ROOT / "labs.json").read_text(encoding="utf-8"))
    db = SessionLocal()
    try:
        for lab in data["labs"]:
            if db.scalar(select(Challenge).where(Challenge.title == lab["title"])):
                print("skip (exists):", lab["title"]); continue
            ch = Challenge(
                title=lab["title"], description=f'{lab["category"]} lab — see lab README.',
                category=lab["category"], difficulty=lab["difficulty"],
                points=lab["points"], flag_hash=hash_flag(lab["flag"]),
                active=True, image_name=lab["slug"],
            )
            db.add(ch); db.flush()
            sol = ROOT / lab["slug"] / "solution.md"
            db.add(Writeup(challenge_id=ch.id,
                           content=sol.read_text(encoding="utf-8") if sol.exists() else "",
                           source="NEXIS curated lab writeup"))
            print("added:", lab["title"])
        db.commit()
    finally:
        db.close()

if __name__ == "__main__":
    main()

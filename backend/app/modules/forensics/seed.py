from sqlalchemy import select
from app.core.db import Base, engine, SessionLocal
from app.core.models import Challenge, Writeup
from app.core.security import hash_password, verify_password
from .evidence import TITLE, DESCRIPTION, KNOWLEDGE, expected_flag


def seed():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        c = db.scalar(select(Challenge).where(Challenge.title == TITLE))
        if c:
            if not c.active or c.category != "Forensics" or not verify_password(expected_flag(), c.flag_hash):
                raise RuntimeError("Existing DF-001 differs from this exercise; inspect it before continuing.")
            if not db.scalar(select(Writeup).where(Writeup.challenge_id == c.id)):
                db.add(Writeup(challenge_id=c.id, content=KNOWLEDGE, source="DF-001 forensic learning guide"))
                db.commit()
            return c.id
        c = Challenge(title=TITLE, description=DESCRIPTION, category="Forensics", difficulty="Easy", points=100, flag_hash=hash_password(expected_flag()))
        db.add(c)
        db.flush()
        db.add(Writeup(challenge_id=c.id, content=KNOWLEDGE, source="DF-001 forensic learning guide"))
        db.commit()
        return c.id


if __name__ == "__main__":
    print(f"DF-001 ready. Challenge ID: {seed()}")

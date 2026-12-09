from sqlalchemy import select
from app.core.db import Base, engine, SessionLocal
from app.core.models import Challenge, Writeup
from app.core.security import hash_password, verify_password
from .asm002 import TITLE, DESCRIPTION, KNOWLEDGE, expected_flag


def seed():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        c = db.scalar(select(Challenge).where(Challenge.title == TITLE))
        if c:
            if not c.active or c.category != "Assembly" or not verify_password(expected_flag(), c.flag_hash):
                raise RuntimeError("Existing ASM-002 differs from this exercise; inspect it before continuing.")
            if not db.scalar(select(Writeup).where(Writeup.challenge_id == c.id)):
                db.add(Writeup(challenge_id=c.id, content=KNOWLEDGE, source="ASM-002 assembly learning guide"))
                db.commit()
            return c.id
        c = Challenge(title=TITLE, description=DESCRIPTION, category="Assembly", difficulty="Hard", points=300, flag_hash=hash_password(expected_flag()))
        db.add(c)
        db.flush()
        db.add(Writeup(challenge_id=c.id, content=KNOWLEDGE, source="ASM-002 assembly learning guide"))
        db.commit()
        return c.id


if __name__ == "__main__":
    print(f"ASM-002 ready. Challenge ID: {seed()}")

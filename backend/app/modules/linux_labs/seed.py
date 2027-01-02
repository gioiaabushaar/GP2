"""Local developer-only catalog registration (run from backend: python -m app.modules.linux_labs.seed).

Creates one Challenge per approved Linux lab if absent; does not overwrite existing data.
No user-supplied Docker image, shell command, or flag is accepted.
"""

import secrets
from sqlalchemy import select
from app.core.db import Base, engine, SessionLocal
from app.core.models import Challenge
from app.core.security import hash_password
from .labs import LABS, Lab


def register(db, lab: Lab) -> None:
    found = db.scalar(select(Challenge).where(Challenge.title == lab.title))
    if found:
        if found.image_name != lab.image or found.category != "Linux":
            raise RuntimeError("Challenge title exists with conflicting image/category; refusing to overwrite")
        print(f"{lab.code}_ALREADY_EXISTS challenge_id={found.id}")
        return
    if db.scalar(select(Challenge).where(Challenge.image_name == lab.image)):
        raise RuntimeError("Image already bound to a different challenge; review catalog manually")
    challenge = Challenge(
        title=lab.title, description=lab.description,
        category="Linux", difficulty=lab.difficulty, points=lab.points(lab.stages),
        image_name=lab.image, active=True,
        flag_hash=hash_password("disabled-linux-flag-" + secrets.token_urlsafe(48)),
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)
    print(f"{lab.code}_REGISTERED challenge_id={challenge.id}")


def main():
    Base.metadata.create_all(bind=engine)  # Local MVP only; use Alembic in production.
    with SessionLocal() as db:
        for lab in LABS.values():
            register(db, lab)


if __name__ == "__main__":
    main()

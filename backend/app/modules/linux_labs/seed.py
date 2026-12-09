"""Local developer-only catalog registration (run from backend: python -m app.modules.linux_labs.seed).

Creates exactly one UNI-02 Challenge if absent; does not overwrite existing data.
No user-supplied Docker image, shell command, or flag is accepted.
"""

import secrets
from sqlalchemy import select
from app.core.db import Base, engine, SessionLocal
from app.core.models import Challenge
from app.core.security import hash_password
from .service import IMAGE

TITLE = "UNI-02 — Basic Linux Commands"


def main():
    Base.metadata.create_all(bind=engine)  # Local MVP only; use Alembic in production.
    with SessionLocal() as db:
        found = db.scalar(select(Challenge).where(Challenge.title == TITLE))
        if found:
            if found.image_name != IMAGE or found.category != "Linux":
                raise RuntimeError("Challenge title exists with conflicting image/category; refusing to overwrite")
            print(f"UNI02_ALREADY_EXISTS challenge_id={found.id}")
            return
        duplicate = db.scalar(select(Challenge).where(Challenge.image_name == IMAGE))
        if duplicate:
            raise RuntimeError("Image already bound to a different challenge; review catalog manually")
        challenge = Challenge(
            title=TITLE,
            description="Local pilot: create, copy, rename, delete, and clean up Linux files in a private Ubuntu sandbox.",
            category="Linux", difficulty="Easy", points=100,
            image_name=IMAGE, active=True,
            flag_hash=hash_password("disabled-linux-flag-" + secrets.token_urlsafe(48)),
        )
        db.add(challenge)
        db.commit()
        db.refresh(challenge)
        print(f"UNI02_REGISTERED challenge_id={challenge.id}")


if __name__ == "__main__":
    main()

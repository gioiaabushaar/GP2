from datetime import datetime, timedelta, timezone
from uuid import uuid4
import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from .db import get_db
from .models import User, RevokedToken
from .config import settings

hasher = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)

def hash_password(value: str) -> str:
    return hasher.hash(value)

def verify_password(value: str, hashed: str) -> bool:
    return hasher.verify(value, hashed)

def make_token(user: User) -> str:
    payload = {
        "sub": str(user.id),
        "jti": uuid4().hex,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.nexis_token_minutes),
    }
    return jwt.encode(payload, settings.nexis_secret_key, algorithm="HS256")

def get_payload(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    """Validate the bearer token and return its claims."""
    if not credentials:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login required")
    try:
        return jwt.decode(
            credentials.credentials,
            settings.nexis_secret_key,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")

def revoke_token(payload: dict, db: Session) -> None:
    """Add a token's jti to the blocklist so it can no longer be used."""
    jti = payload.get("jti")
    if not jti or db.get(RevokedToken, jti):
        return
    expires_at = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    db.add(RevokedToken(jti=jti, expires_at=expires_at))
    db.commit()

def current_user(
    payload: dict = Depends(get_payload),
    db: Session = Depends(get_db),
) -> User:
    jti = payload.get("jti")
    if jti and db.get(RevokedToken, jti):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token has been revoked")

    try:
        uid = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")

    user = db.get(User, uid)
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account unavailable")
    return user

def instructor(user: User = Depends(current_user)) -> User:
    if user.role != "instructor":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Instructor access required")
    return user

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import SessionToken, User
from .utils import sha256_text, utcnow

PBKDF2_ITERATIONS = 310_000


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(
        PBKDF2_ITERATIONS,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt_b64, digest_b64 = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_session(db: Session, user: User) -> str:
    raw_token = secrets.token_urlsafe(40)
    now = utcnow()
    session = SessionToken(
        user_id=user.id,
        token_hash=sha256_text(raw_token),
        created_at=now,
        expires_at=now + timedelta(days=settings.session_days),
        last_used_at=now,
    )
    db.add(session)
    db.flush()
    return raw_token


def resolve_session(db: Session, raw_token: str | None) -> User | None:
    if not raw_token:
        return None
    token_hash = sha256_text(raw_token)
    session = db.scalar(select(SessionToken).where(SessionToken.token_hash == token_hash))
    if not session:
        return None
    now = utcnow()
    if session.expires_at <= now:
        db.delete(session)
        db.commit()
        return None
    user = db.get(User, session.user_id)
    if not user:
        return None
    # Avoid writing on every request; update at most once per five minutes.
    if (now - session.last_used_at).total_seconds() > 300:
        session.last_used_at = now
        db.commit()
    return user


def revoke_session(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    token_hash = sha256_text(raw_token)
    session = db.scalar(select(SessionToken).where(SessionToken.token_hash == token_hash))
    if session:
        db.delete(session)
        db.commit()

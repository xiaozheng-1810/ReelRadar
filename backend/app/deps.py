from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .database import get_db
from .models import User
from .security import resolve_session


def extract_token(request: Request) -> str | None:
    auth = request.headers.get("authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    cookie = request.cookies.get("cmm_session")
    if cookie:
        return cookie
    query_token = request.query_params.get("token")
    if query_token:
        return query_token
    return None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = resolve_session(db, extract_token(request))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已失效，请重新登录")
    return user


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    return resolve_session(db, extract_token(request))

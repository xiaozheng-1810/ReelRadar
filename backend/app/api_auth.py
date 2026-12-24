from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .deps import extract_token, get_current_user
from .models import User
from .schemas import LoginIn, RegisterIn
from .security import create_session, hash_password, revoke_session, verify_password
from .services.runtime import audit
from .services.serializers import user_to_dict

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(key="cmm_session", value=token, httponly=True, samesite="lax", max_age=settings.session_days * 86400, path="/")


def _auth_response(response: Response, db: Session, user: User, *, created: bool = False) -> dict:
    token = create_session(db, user)
    audit(db, user, "register" if created else "login", "user", user.id, {"username": user.username})
    db.commit()
    _set_cookie(response, token)
    return {"token": token, "user": user_to_dict(user), "created": created}


@router.post("/register")
def register(payload: RegisterIn, response: Response, db: Session = Depends(get_db)) -> dict:
    exists = db.scalar(select(User).where(func.lower(User.username) == payload.username.lower()))
    if exists:
        raise HTTPException(status_code=409, detail="该账号已存在，请直接登录")
    user = User(username=payload.username, display_name=payload.display_name.strip() or payload.username, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()
    return _auth_response(response, db, user, created=True)


@router.post("/login")
def login(payload: LoginIn, response: Response, db: Session = Depends(get_db)) -> dict:
    username = payload.username.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.username) == username))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号或密码不正确")
    return _auth_response(response, db, user)


@router.get("/me")
def me(user: User = Depends(get_current_user)) -> dict:
    return {"user": user_to_dict(user)}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    token = extract_token(request)
    if token:
        revoke_session(db, token)
    response.delete_cookie("cmm_session", path="/")
    return {"ok": True}

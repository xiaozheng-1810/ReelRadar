from __future__ import annotations

import os
import threading
from typing import Any

from sqlalchemy.orm import Session

from ..config import mock_crawl_enabled, settings
from ..models import AppSetting, AuditLog, User
from ..utils import iso_utc, redact, utcnow
from .crawler import RuntimeOptions


DEFAULT_RUNTIME_OPTIONS = {
    "top_n": settings.default_top_n,
    "min_delay_seconds": max(5.0, settings.default_min_delay),
    "max_delay_seconds": max(5.0, settings.default_max_delay),
    "download_video": True,
    "download_cover": True,
}


def credentials_configured() -> bool:
    phone = (os.getenv("CMM_TARGET_PHONE") or os.getenv("CMM_USER") or "").strip()
    password = os.getenv("CMM_TARGET_PASSWORD") or os.getenv("CMM_PASS") or ""
    return bool(phone and password)


def get_setting(db: Session, key: str, default: Any = None) -> Any:
    row = db.get(AppSetting, key)
    if not row or row.value is None:
        return default
    return row.value


def set_setting(db: Session, key: str, value: Any) -> AppSetting:
    row = db.get(AppSetting, key)
    if row:
        row.value = value
        row.updated_at = utcnow()
    else:
        row = AppSetting(key=key, value=value, updated_at=utcnow())
        db.add(row)
    db.flush()
    return row


def get_runtime_options(db: Session) -> RuntimeOptions:
    stored = get_setting(db, "runtime_options", {}) or {}
    merged = dict(DEFAULT_RUNTIME_OPTIONS)
    for key in DEFAULT_RUNTIME_OPTIONS:
        if key in stored:
            merged[key] = stored[key]
    merged["min_delay_seconds"] = max(5.0, float(merged["min_delay_seconds"]))
    merged["max_delay_seconds"] = max(merged["min_delay_seconds"], float(merged["max_delay_seconds"]))
    merged["top_n"] = max(1, min(10, int(merged["top_n"])))
    return RuntimeOptions(**merged)


def update_runtime_options(db: Session, payload: dict[str, Any]) -> RuntimeOptions:
    current = vars(get_runtime_options(db)).copy()
    current.update({key: payload[key] for key in DEFAULT_RUNTIME_OPTIONS if key in payload})
    set_setting(db, "runtime_options", current)
    return get_runtime_options(db)


def get_target_session_status(db: Session) -> dict[str, Any]:
    if mock_crawl_enabled():
        return {
            "status": "mock",
            "message": "本地 Mock 演示模式：不会访问真实目标站或使用目标站会话。",
            "has_state": False,
            "credentials_configured": False,
            "updated_at": None,
        }
    stored = get_setting(db, "target_session_status", {}) or {}
    has_state = settings.target_state_path.exists()
    default_status = "logged_in" if has_state else "login_required"
    return {
        "status": stored.get("status") or default_status,
        "message": stored.get("message") or ("目标站点会话已就绪" if has_state else "尚未登录目标站点"),
        "has_state": has_state,
        "credentials_configured": credentials_configured(),
        "updated_at": stored.get("updated_at"),
    }


def set_target_session_status(db: Session, status: str, message: str) -> dict[str, Any]:
    if mock_crawl_enabled():
        return get_target_session_status(db)
    value = {"status": status, "message": message, "updated_at": iso_utc(utcnow())}
    set_setting(db, "target_session_status", value)
    db.commit()
    return {**value, "has_state": settings.target_state_path.exists(), "credentials_configured": credentials_configured()}


def audit(db: Session, user: User | None, action: str, entity_type: str = "", entity_id: Any = "", detail: dict[str, Any] | None = None) -> None:
    db.add(AuditLog(user_id=user.id if user else None, action=action, entity_type=entity_type, entity_id=str(entity_id or ""), detail=redact(detail or {}), created_at=utcnow()))
    db.flush()

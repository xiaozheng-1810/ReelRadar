from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import mock_crawl_enabled, settings
from .database import get_db
from .deps import get_current_user
from .models import Condition, CrawlJob, CrawlSnapshot, FilterSchema, User, Video, VideoFile
from .schemas import SettingsIn
from .services.crawler import CrawlError, RuntimeOptions, TargetCrawler
from .services.filters import default_schema, schema_with_probe
from .services.jobs import crawl_manager
from .services.library import snapshot_to_dict
from .services.runtime import (
    audit,
    credentials_configured,
    get_runtime_options,
    get_target_session_status,
    update_runtime_options,
)
from .services.serializers import condition_to_dict, job_to_dict
from .services.target_login import clear_target_session, login_running, start_interactive_login
from .utils import iso_utc, utcnow

router = APIRouter(prefix="/api", tags=["core"])


def current_schema(db: Session) -> dict:
    row = db.scalar(select(FilterSchema).order_by(FilterSchema.id.desc()).limit(1))
    if row:
        return {**(row.schema or {}), "detected_at": iso_utc(row.detected_at), "source_url": row.source_url, "version": row.version}
    return default_schema()


@router.get("/dashboard")
def dashboard(condition_id: int | None = Query(default=None), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    active_videos = db.scalar(select(func.count(Video.id)).where(Video.deleted_at.is_(None))) or 0
    trash_videos = db.scalar(select(func.count(Video.id)).where(Video.deleted_at.is_not(None))) or 0
    active_conditions = db.scalar(select(func.count(Condition.id)).where(Condition.deleted_at.is_(None))) or 0
    running_jobs = db.scalar(select(func.count(CrawlJob.id)).where(CrawlJob.status.in_(["queued", "running"]))) or 0
    storage_bytes = db.scalar(select(func.coalesce(func.sum(VideoFile.size_bytes), 0)).where(VideoFile.status == "downloaded")) or 0
    seven_days_ago = utcnow() - timedelta(days=7)
    finished_jobs = list(db.scalars(select(CrawlJob).where(CrawlJob.created_at >= seven_days_ago, CrawlJob.status.in_(["success", "failed", "cancelled"]))).all())
    success_count = sum(1 for job in finished_jobs if job.status == "success")
    success_rate = round(success_count * 100 / len(finished_jobs), 1) if finished_jobs else 100.0

    recent_jobs = list(db.scalars(select(CrawlJob).order_by(CrawlJob.id.desc()).limit(8)).all())
    conditions = list(db.scalars(select(Condition).where(Condition.deleted_at.is_(None)).order_by(Condition.updated_at.desc()).limit(10)).all())

    snapshot_query = select(CrawlSnapshot).where(CrawlSnapshot.status == "success").order_by(CrawlSnapshot.id.desc()).limit(1)
    if condition_id is not None:
        snapshot_query = select(CrawlSnapshot).where(CrawlSnapshot.condition_id == condition_id, CrawlSnapshot.status == "success").order_by(CrawlSnapshot.id.desc()).limit(1)
    snapshot = db.scalar(snapshot_query)
    selected_condition = db.get(Condition, snapshot.condition_id) if snapshot and snapshot.condition_id else None

    return {
        "stats": {
            "active_videos": active_videos,
            "trash_videos": trash_videos,
            "active_conditions": active_conditions,
            "running_jobs": running_jobs,
            "success_rate": success_rate,
            "storage_bytes": int(storage_bytes or 0),
            "recent_jobs": len(finished_jobs),
        },
        "target_session": get_target_session_status(db),
        "runtime_options": vars(get_runtime_options(db)),
        "recent_jobs": [job_to_dict(job) for job in recent_jobs],
        "conditions": [condition_to_dict(db, item) for item in conditions],
        "latest_snapshot": snapshot_to_dict(db, snapshot) if snapshot else None,
        "selected_condition": condition_to_dict(db, selected_condition) if selected_condition else None,
        "schema_version": (current_schema(db) or {}).get("version"),
    }


@router.get("/schema")
def get_schema(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return {"schema": current_schema(db), "target_session": get_target_session_status(db)}


@router.post("/schema/probe")
def probe_schema(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    if mock_crawl_enabled():
        raise HTTPException(status_code=409, detail={"code": "MOCK_MODE", "message": "当前处于本地 Mock 演示模式，不会探测真实目标站。关闭 Mock 模式并人工确认后再刷新结构感知。"})
    base = current_schema(db) or default_schema()
    crawler = TargetCrawler(RuntimeOptions(), job_id=0)
    try:
        probe = crawler.probe_schema()
    except CrawlError as exc:
        raise HTTPException(status_code=409, detail={"code": exc.code, "message": exc.message, "details": exc.details})
    finally:
        crawler.cleanup_incoming()
    merged = schema_with_probe(base, probe)
    row = FilterSchema(source_url=settings.target_url, version=merged["version"], schema=merged, detected_at=utcnow())
    db.add(row)
    audit(db, user, "probe_filter_schema", "filter_schema", merged["version"], {"source": "live_probe"})
    db.commit()
    return {"schema": merged, "message": "结构感知已完成，已更新筛选条件结构"}


@router.get("/target/status")
def target_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    status = get_target_session_status(db)
    if mock_crawl_enabled():
        status["login_window_running"] = False
        return status
    status["login_window_running"] = login_running()
    return status


@router.post("/target/login")
def target_login(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    if mock_crawl_enabled():
        raise HTTPException(status_code=409, detail={"code": "MOCK_MODE", "message": "当前处于本地 Mock 演示模式，不会打开目标站登录窗口或访问真实目标站。"})
    accepted, message = start_interactive_login()
    audit(db, user, "start_target_login", "target_session", "", {})
    db.commit()
    return {"accepted": accepted, "message": message, "login_window_running": login_running()}


@router.delete("/target/session")
def delete_target_session(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    if mock_crawl_enabled():
        raise HTTPException(status_code=409, detail={"code": "MOCK_MODE", "message": "当前处于本地 Mock 演示模式，不会修改目标站登录会话。"})
    clear_target_session()
    audit(db, user, "clear_target_session", "target_session", "", {})
    db.commit()
    return {"ok": True, "message": "目标站点会话已清除"}


@router.get("/settings")
def get_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    if mock_crawl_enabled():
        return {
            "runtime": vars(get_runtime_options(db)),
            "data_dir": str(settings.data_dir),
            "media_dir": str(settings.media_dir),
            "target_url": settings.target_url,
            "chrome_path": settings.chrome_path or "",
            "scheduler_min_interval_minutes": settings.scheduler_min_interval_minutes,
            "credentials_configured": False,
            "target_session": {**get_target_session_status(db), "status": "mock", "message": "本地 Mock 演示模式：不会访问真实目标站或使用目标站会话。", "has_state": False},
            "risk_policy": ["当前为本地 Mock 演示模式，不访问真实目标站", "单任务串行，所有筛选与切换动作按随机间隔执行"],
        }
    runtime = vars(get_runtime_options(db))
    from .services.crawl_gate import evaluate_crawl_gate
    gate = evaluate_crawl_gate(db)
    return {
        "runtime": runtime,
        "data_dir": str(settings.data_dir),
        "media_dir": str(settings.media_dir),
        "target_url": settings.target_url,
        "chrome_path": settings.chrome_path or "",
        "scheduler_min_interval_minutes": settings.scheduler_min_interval_minutes,
        "crawl_gate": gate,
        "credentials_configured": credentials_configured(),
        "target_session": get_target_session_status(db),
        "risk_policy": [
            "单任务串行，所有筛选与切换动作按随机间隔执行",
            "卡片切换默认随机等待 5–12 秒，可在本页调整但最低 5 秒",
            "检测到 403/429、验证码、访问频繁、180027/自动化读取提示或登录失效时立即停止，不自动重试",
            "风控停止后关联定时任务自动暂停；全局风控冷却期间任何真实抓取入口都会被拒绝，需人工确认后再发起",
            "不破解加密接口与签名，只复用已登录浏览器中的真实页面交互",
        ],
    }


@router.put("/settings")
def put_settings(payload: SettingsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    options = update_runtime_options(db, payload.model_dump())
    audit(db, user, "update_settings", "runtime_options", "", options.__dict__)
    db.commit()
    return {"runtime": vars(options), "message": "运行参数已保存"}


@router.get("/audit-logs")
def audit_logs(limit: int = Query(default=80, ge=1, le=300), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    from .models import AuditLog

    rows = list(db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all())
    return {
        "items": [
            {
                "id": row.id,
                "user_id": row.user_id,
                "action": row.action,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "detail": row.detail or {},
                "created_at": iso_utc(row.created_at),
            }
            for row in rows
        ]
    }

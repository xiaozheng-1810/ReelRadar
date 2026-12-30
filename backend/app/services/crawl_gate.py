"""真实抓取闸门：风控冷却、跨任务最小间隔、每日真实抓取上限。

Mock 模式（CMM_MOCK_CRAWL=1）不受限制，避免影响本地演示和自动化测试。
限制只针对会访问目标站的真实任务：手动立即抓取、重试、定时任务入队与执行前兜底。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..config import mock_crawl_enabled, settings
from ..models import CrawlJob
from ..utils import utcnow


class CrawlGateRejected(Exception):
    """真实抓取被本地保护规则拒绝；消息面向用户，说明原因和下一步。"""

    def __init__(self, message: str, *, code: str = "CRAWL_GATE_BLOCKED", details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}


GATE_ERROR_CODES = ("RISK_COOLDOWN", "MIN_INTERVAL", "DAILY_LIMIT", "CRAWL_GATE_BLOCKED")


def _format_remaining(delta: timedelta) -> str:
    total = max(0, int(delta.total_seconds()))
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours} 小时 {minutes} 分钟"
    if minutes:
        return f"{minutes} 分钟 {seconds} 秒"
    return f"{seconds} 秒"


def _cooldown_until(latest_risk: CrawlJob | None) -> datetime | None:
    if latest_risk is None:
        return None
    anchor = latest_risk.finished_at or latest_risk.created_at
    if anchor is None or settings.real_crawl_cooldown_minutes <= 0:
        return None
    return anchor + timedelta(minutes=settings.real_crawl_cooldown_minutes)


def _local_day_bounds_utc(now_utc: datetime) -> tuple[datetime, datetime]:
    """把“本地自然日”的起止换算成数据库使用的 naive UTC，便于提示“今日”。"""
    local_now = now_utc.replace(tzinfo=timezone.utc).astimezone()
    start_local = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    end_local = start_local + timedelta(days=1)
    start_utc = start_local.astimezone(timezone.utc).replace(tzinfo=None)
    end_utc = end_local.astimezone(timezone.utc).replace(tzinfo=None)
    return start_utc, end_utc


def _attempted_jobs_query(exclude_job_id: int | None = None):
    """真正发起过的真实任务：排除 Mock 和仅被本地闸门拦下的任务（它们未访问平台）。"""
    query = select(CrawlJob).where(
        CrawlJob.trigger != "mock",
        or_(CrawlJob.error_code.is_(None), CrawlJob.error_code.notin_(GATE_ERROR_CODES)),
    )
    if exclude_job_id is not None:
        query = query.where(CrawlJob.id != exclude_job_id)
    return query


def evaluate_crawl_gate(db: Session, *, now: datetime | None = None, exclude_job_id: int | None = None) -> dict[str, Any]:
    """返回当前是否允许发起一次真实抓取，以及原因和剩余时间；只读，不写数据库。"""
    if mock_crawl_enabled():
        return {
            "allowed": True,
            "mock": True,
            "code": None,
            "message": None,
            "limits": {
                "risk_cooldown_minutes": 0,
                "min_interval_minutes": 0,
                "daily_limit": 0,
                "mode": "mock",
            },
        }
    now = now or utcnow()
    limits = {
        "risk_cooldown_minutes": settings.real_crawl_cooldown_minutes,
        "min_interval_minutes": settings.real_crawl_min_interval_minutes,
        "daily_limit": settings.real_crawl_daily_limit,
        "mode": "real",
    }

    # 1) 风控冷却：最近一次风控停止后，冷却结束前拒绝任何真实抓取。
    latest_risk = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.risk_detected.is_(True))
        .order_by(CrawlJob.id.desc())
        .limit(1)
    )
    cooldown_until = _cooldown_until(latest_risk)
    if cooldown_until is not None and now < cooldown_until:
        remaining = int((cooldown_until - now).total_seconds())
        return {
            "allowed": False,
            "mock": False,
            "code": "RISK_COOLDOWN",
            "message": (
                f"平台风控冷却中，剩余 {_format_remaining(cooldown_until - now)}。"
                "冷却结束后仍需人工确认账号状态后再发起真实抓取；本次未发出任何平台请求。"
            ),
            "details": {
                "reason": "risk_cooldown",
                "cooldown_until": cooldown_until.isoformat() + "Z",
                "remaining_seconds": remaining,
            },
            "limits": limits,
        }

    # 2) 跨任务最小间隔：两次真实抓取之间至少间隔配置的分钟数。
    min_interval = settings.real_crawl_min_interval_minutes
    attempted_query = _attempted_jobs_query(exclude_job_id)
    if min_interval > 0:
        latest_job = db.scalar(attempted_query.order_by(CrawlJob.id.desc()).limit(1))
        if latest_job is not None:
            anchor = latest_job.finished_at or latest_job.started_at or latest_job.created_at
            if anchor is not None:
                next_allowed = anchor + timedelta(minutes=min_interval)
                if now < next_allowed:
                    remaining = int((next_allowed - now).total_seconds())
                    return {
                        "allowed": False,
                        "mock": False,
                        "code": "MIN_INTERVAL",
                        "message": (
                            f"距上次真实抓取不足 {min_interval} 分钟，请再等 {_format_remaining(next_allowed - now)} 后重试；"
                            "本次未发出任何平台请求。"
                        ),
                        "details": {
                            "reason": "min_interval",
                            "next_allowed_at": next_allowed.isoformat() + "Z",
                            "remaining_seconds": remaining,
                        },
                        "limits": limits,
                    }

    # 3) 每日真实抓取上限：按本地自然日统计当日真正发起过的真实任务（含被风控中断的尝试）。
    daily_limit = settings.real_crawl_daily_limit
    if daily_limit > 0:
        day_start, day_end = _local_day_bounds_utc(now)
        count = len(
            list(
                db.scalars(
                    attempted_query.where(CrawlJob.created_at >= day_start, CrawlJob.created_at < day_end)
                ).all()
            )
        )
        if count >= daily_limit:
            return {
                "allowed": False,
                "mock": False,
                "code": "DAILY_LIMIT",
                "message": (
                    f"今日真实抓取次数已达上限（{daily_limit}/{daily_limit}），请明天再试；本次未发出任何平台请求。"
                ),
                "details": {"reason": "daily_limit", "daily_limit": daily_limit, "used_today": count},
                "limits": limits,
            }

    return {"allowed": True, "mock": False, "code": None, "message": None, "limits": limits}


def check_real_crawl_gate(db: Session, *, now: datetime | None = None, exclude_job_id: int | None = None) -> None:
    """在真实任务入队/执行前检查本地保护规则，不通过时抛 CrawlGateRejected。"""
    result = evaluate_crawl_gate(db, now=now, exclude_job_id=exclude_job_id)
    if result.get("allowed"):
        return
    raise CrawlGateRejected(result["message"], code=result.get("code") or "CRAWL_GATE_BLOCKED", details=result.get("details") or {})

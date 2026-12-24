from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Condition, CrawlJob, CrawlLog, CrawlSnapshot, MetricHistory, RankingItem, ScheduledTask, Video
from ..utils import iso_utc
from .library import snapshot_to_dict, video_to_dict


def user_to_dict(user) -> dict[str, Any]:
    return {"id": user.id, "username": user.username, "display_name": user.display_name or user.username, "created_at": iso_utc(user.created_at)}


def condition_to_dict(db: Session, condition: Condition) -> dict[str, Any]:
    latest = db.scalar(
        select(CrawlSnapshot)
        .where(CrawlSnapshot.condition_id == condition.id, CrawlSnapshot.status == "success")
        .order_by(CrawlSnapshot.id.desc())
        .limit(1)
    )
    latest_job = db.scalar(select(CrawlJob).where(CrawlJob.condition_id == condition.id).order_by(CrawlJob.id.desc()).limit(1))
    schedule = db.scalar(select(ScheduledTask).where(ScheduledTask.condition_id == condition.id).order_by(ScheduledTask.id.desc()).limit(1))
    job_count = db.scalar(select(func.count(CrawlJob.id)).where(CrawlJob.condition_id == condition.id)) or 0
    video_count = db.scalar(select(func.count(func.distinct(RankingItem.video_id))).where(RankingItem.snapshot_id == latest.id, RankingItem.rank.is_not(None))) if latest else 0
    return {
        "id": condition.id,
        "name": condition.name,
        "filters": condition.filters or {},
        "fingerprint": condition.fingerprint,
        "created_at": iso_utc(condition.created_at),
        "updated_at": iso_utc(condition.updated_at),
        "job_count": job_count,
        "latest_snapshot": {
            "id": latest.id,
            "captured_at": iso_utc(latest.captured_at),
            "total_results": latest.total_results,
            "summary": latest.summary or {},
            "video_count": video_count,
        } if latest else None,
        "latest_job": job_to_dict(latest_job) if latest_job else None,
        "schedule": schedule_to_dict(schedule) if schedule else None,
    }


def job_to_dict(job: CrawlJob, *, include_logs: bool = False, db: Session | None = None) -> dict[str, Any]:
    data = {
        "id": job.id,
        "condition_id": job.condition_id,
        "condition_name": job.condition.name if job.condition else "已删除条件",
        "created_by_id": job.created_by_id,
        "created_by_name": (job.creator.display_name or job.creator.username) if job.creator else "定时任务",
        "trigger": job.trigger,
        "status": job.status,
        "progress": job.progress,
        "stage": job.stage,
        "message": job.message,
        "error_code": job.error_code,
        "error_message": job.error_message,
        "risk_detected": job.risk_detected,
        "cancel_requested": job.cancel_requested,
        "total_items": job.total_items,
        "downloaded_items": job.downloaded_items,
        "created_at": iso_utc(job.created_at),
        "started_at": iso_utc(job.started_at),
        "finished_at": iso_utc(job.finished_at),
        "snapshot_id": job.snapshot.id if job.snapshot else None,
    }
    if include_logs:
        logs = list(db.scalars(select(CrawlLog).where(CrawlLog.job_id == job.id).order_by(CrawlLog.id.asc())).all()) if db else list(job.logs)
        data["logs"] = [
            {"id": log.id, "level": log.level, "message": log.message, "details": log.details or {}, "created_at": iso_utc(log.created_at)}
            for log in logs
        ]
    return data


def schedule_to_dict(task: ScheduledTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "name": task.name,
        "condition_id": task.condition_id,
        "condition_name": task.condition.name if task.condition else "",
        "enabled": task.enabled,
        "interval_minutes": task.interval_minutes,
        "next_run_at": iso_utc(task.next_run_at),
        "last_run_at": iso_utc(task.last_run_at),
        "last_job_id": task.last_job_id,
        "created_at": iso_utc(task.created_at),
        "updated_at": iso_utc(task.updated_at),
    }


def video_detail_dict(db: Session, video: Video) -> dict[str, Any]:
    data = video_to_dict(video)
    histories = list(db.scalars(select(RankingItem).where(RankingItem.video_id == video.id).order_by(RankingItem.id.desc()).limit(30)).all())
    data["rank_history"] = [
        {
            "snapshot_id": item.snapshot_id,
            "rank": item.rank,
            "previous_rank": item.previous_rank,
            "change_type": item.change_type,
            "captured_at": iso_utc(item.snapshot.captured_at) if item.snapshot else None,
            "metrics": item.metrics or {},
        }
        for item in histories
    ]
    metric_rows = list(db.scalars(select(MetricHistory).where(MetricHistory.video_id == video.id).order_by(MetricHistory.id.desc()).limit(30)).all())
    data["metric_history"] = [
        {"captured_at": iso_utc(row.captured_at), "snapshot_id": row.snapshot_id, "metrics": row.metrics or {}}
        for row in metric_rows
    ]
    return data

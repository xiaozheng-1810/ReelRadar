from __future__ import annotations

import csv
import io
from datetime import timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response, StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .deps import get_current_user
from .models import Condition, CrawlJob, CrawlLog, CrawlSnapshot, MetricHistory, RankingItem, ScheduledTask, User, Video, VideoFile
from .schemas import ConditionIn, DeleteVideoIn, ScheduleIn, ScheduleUpdateIn, VideoIdsIn
from .services.filters import condition_fingerprint, filter_summary, normalize_filters
from .services.crawl_gate import CrawlGateRejected, check_real_crawl_gate
from .services.jobs import crawl_manager
from .services.library import purge_video, resolve_local_path, snapshot_to_dict, video_to_dict
from .services.runtime import audit
from .services.scheduler import scheduler_service
from .services.serializers import condition_to_dict, job_to_dict, schedule_to_dict, video_detail_dict
from .utils import iso_utc, safe_filename, utcnow

router = APIRouter(prefix="/api", tags=["manage"])


def _active_condition(db: Session, condition_id: int) -> Condition:
    condition = db.get(Condition, condition_id)
    if not condition or condition.deleted_at is not None:
        raise HTTPException(status_code=404, detail="筛选条件不存在或已删除")
    return condition


def _ensure_no_active_job(db: Session, condition_id: int) -> None:
    active = db.scalar(select(CrawlJob).where(CrawlJob.condition_id == condition_id, CrawlJob.status.in_(["queued", "running"])).order_by(CrawlJob.id.desc()).limit(1))
    if active:
        raise HTTPException(status_code=409, detail={"message": "该条件已有任务正在排队或执行", "job_id": active.id})


@router.get("/conditions")
def list_conditions(include_deleted: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    query = select(Condition).order_by(Condition.updated_at.desc())
    if not include_deleted:
        query = query.where(Condition.deleted_at.is_(None))
    rows = list(db.scalars(query).all())
    return {"items": [condition_to_dict(db, item) for item in rows]}


@router.post("/conditions")
def create_condition(payload: ConditionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    normalized = normalize_filters(payload.filters)
    fingerprint = condition_fingerprint(normalized)
    duplicate = db.scalar(select(Condition).where(Condition.fingerprint == fingerprint, Condition.deleted_at.is_(None)).limit(1))
    if duplicate:
        raise HTTPException(status_code=409, detail={"message": f"相同筛选条件已存在：「{duplicate.name}」。请直接使用该条件重新抓取，以便与本地十条比较更新。", "existing_id": duplicate.id})
    condition = Condition(name=payload.name.strip(), filters=normalized, fingerprint=fingerprint, owner_id=user.id)
    db.add(condition)
    db.flush()
    audit(db, user, "create_condition", "condition", condition.id, {"name": condition.name, "filters": normalized})
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        duplicate = db.scalar(select(Condition).where(Condition.fingerprint == fingerprint, Condition.deleted_at.is_(None)).limit(1))
        detail = {"message": "相同筛选条件已存在，请直接使用已有条件", "existing_id": duplicate.id if duplicate else None}
        raise HTTPException(status_code=409, detail=detail) from exc
    db.refresh(condition)
    return {"condition": condition_to_dict(db, condition), "message": "筛选条件已创建"}


@router.get("/conditions/{condition_id}")
def get_condition(condition_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    condition = _active_condition(db, condition_id)
    data = condition_to_dict(db, condition)
    data["filter_summary"] = filter_summary(condition.filters or {})
    return {"condition": data}


@router.put("/conditions/{condition_id}")
def update_condition(condition_id: int, payload: ConditionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    condition = _active_condition(db, condition_id)
    normalized = normalize_filters(payload.filters)
    fingerprint = condition_fingerprint(normalized)
    snapshot_count = db.scalar(select(func.count(CrawlSnapshot.id)).where(CrawlSnapshot.condition_id == condition.id)) or 0
    if fingerprint != condition.fingerprint and snapshot_count > 0:
        raise HTTPException(status_code=409, detail="该条件已有抓取历史。为保证“同一条件比较”准确，不能直接修改筛选字段，请新建一个条件。")
    if fingerprint != condition.fingerprint:
        duplicate = db.scalar(select(Condition).where(Condition.fingerprint == fingerprint, Condition.deleted_at.is_(None), Condition.id != condition.id).limit(1))
        if duplicate:
            raise HTTPException(status_code=409, detail=f"相同筛选条件已存在于「{duplicate.name}」")
    condition.name = payload.name.strip()
    condition.filters = normalized
    condition.fingerprint = fingerprint
    condition.updated_at = utcnow()
    audit(db, user, "update_condition", "condition", condition.id, {"name": condition.name, "filters": normalized})
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        duplicate = db.scalar(select(Condition).where(Condition.fingerprint == fingerprint, Condition.deleted_at.is_(None), Condition.id != condition_id).limit(1))
        detail = f"相同筛选条件已存在于「{duplicate.name}」" if duplicate else "相同筛选条件已存在"
        raise HTTPException(status_code=409, detail=detail) from exc
    db.refresh(condition)
    return {"condition": condition_to_dict(db, condition), "message": "筛选条件已更新"}


@router.delete("/conditions/{condition_id}")
def delete_condition(condition_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    condition = _active_condition(db, condition_id)
    condition.deleted_at = utcnow()
    tasks = list(db.scalars(select(ScheduledTask).where(ScheduledTask.condition_id == condition.id)).all())
    for task in tasks:
        task.enabled = False
    audit(db, user, "delete_condition", "condition", condition.id, {"name": condition.name})
    db.commit()
    return {"ok": True, "message": "筛选条件已删除，历史快照仍保留"}


@router.post("/conditions/{condition_id}/crawl")
def start_condition_crawl(condition_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    condition = _active_condition(db, condition_id)
    _ensure_no_active_job(db, condition.id)
    try:
        check_real_crawl_gate(db)
    except CrawlGateRejected as exc:
        raise HTTPException(status_code=429, detail={"message": exc.message, "code": exc.code, **exc.details}) from exc
    job = CrawlJob(condition_id=condition.id, created_by_id=user.id, trigger="manual", status="queued", progress=0, stage="等待执行", message="已加入单并发抓取队列", total_items=10)
    db.add(job)
    db.flush()
    audit(db, user, "start_crawl", "crawl_job", job.id, {"condition_id": condition.id, "condition_name": condition.name})
    db.commit()
    crawl_manager.submit(job.id)
    return {"job": job_to_dict(job), "message": "抓取任务已入队"}


@router.get("/jobs")
def list_jobs(limit: int = Query(default=80, ge=1, le=300), status: str | None = Query(default=None), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    query = select(CrawlJob).order_by(CrawlJob.id.desc()).limit(limit)
    if status:
        query = select(CrawlJob).where(CrawlJob.status == status).order_by(CrawlJob.id.desc()).limit(limit)
    rows = list(db.scalars(query).all())
    return {"items": [job_to_dict(job) for job in rows], "active_count": crawl_manager.active_count()}


@router.get("/jobs/{job_id}")
def get_job(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    job = db.get(CrawlJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="任务不存在")
    data = job_to_dict(job, include_logs=True, db=db)
    data["snapshot"] = snapshot_to_dict(db, job.snapshot) if job.snapshot else None
    return {"job": data}


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    job = db.get(CrawlJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="任务不存在")
    ok = crawl_manager.cancel(job.id)
    if not ok:
        raise HTTPException(status_code=409, detail="任务已结束，无法取消")
    audit(db, user, "cancel_job", "crawl_job", job.id, {})
    db.commit()
    return {"ok": True, "message": "已发出取消指令，当前等待动作结束后会立即停止"}


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: int, confirm_risk: bool = Query(default=False), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    old = db.get(CrawlJob, job_id)
    if not old or not old.condition_id:
        raise HTTPException(status_code=404, detail="任务或对应条件不存在")
    if old.risk_detected and not confirm_risk:
        raise HTTPException(status_code=409, detail="该任务曾触发风控，请人工确认账号状态后再重试")
    condition = _active_condition(db, old.condition_id)
    _ensure_no_active_job(db, condition.id)
    try:
        check_real_crawl_gate(db)
    except CrawlGateRejected as exc:
        raise HTTPException(status_code=429, detail={"message": exc.message, "code": exc.code, **exc.details}) from exc
    job = CrawlJob(condition_id=condition.id, created_by_id=user.id, trigger="manual", status="queued", progress=0, stage="等待执行", message="重试任务已入队", total_items=10)
    db.add(job)
    db.flush()
    audit(db, user, "retry_job", "crawl_job", job.id, {"source_job_id": old.id})
    db.commit()
    crawl_manager.submit(job.id)
    return {"job": job_to_dict(job), "message": "重试任务已入队"}


@router.get("/ranking")
def get_ranking(condition_id: int | None = Query(default=None), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    query = select(CrawlSnapshot).where(CrawlSnapshot.status == "success").order_by(CrawlSnapshot.id.desc()).limit(1)
    if condition_id is not None:
        query = select(CrawlSnapshot).where(CrawlSnapshot.condition_id == condition_id, CrawlSnapshot.status == "success").order_by(CrawlSnapshot.id.desc()).limit(1)
    snapshot = db.scalar(query)
    if not snapshot:
        return {"snapshot": None, "condition": None, "history": []}
    condition = db.get(Condition, snapshot.condition_id) if snapshot.condition_id else None
    history_query = select(CrawlSnapshot).where(CrawlSnapshot.status == "success").order_by(CrawlSnapshot.id.desc()).limit(14)
    if condition:
        history_query = select(CrawlSnapshot).where(CrawlSnapshot.status == "success", CrawlSnapshot.condition_id == condition.id).order_by(CrawlSnapshot.id.desc()).limit(14)
    history_rows = list(reversed(list(db.scalars(history_query).all())))
    return {
        "snapshot": snapshot_to_dict(db, snapshot),
        "condition": condition_to_dict(db, condition) if condition else None,
        "history": [
            {
                "id": row.id,
                "captured_at": iso_utc(row.captured_at),
                "total_results": row.total_results,
                "new_count": (row.summary or {}).get("new_count", 0),
                "retained_count": (row.summary or {}).get("retained_count", 0),
                "dropped_count": (row.summary or {}).get("dropped_count", 0),
            }
            for row in history_rows
        ],
    }


def _video_filter_conditions(db: Session, *, search: str, deleted: bool, condition_id: int | None, has_video: bool | None = None, ids: str = "") -> list:
    conditions = [Video.deleted_at.is_not(None) if deleted else Video.deleted_at.is_(None)]
    if search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(or_(Video.title.ilike(pattern), Video.author_name.ilike(pattern), Video.platform_video_id.ilike(pattern)))
    if condition_id is not None:
        latest = db.scalar(
            select(CrawlSnapshot)
            .where(CrawlSnapshot.condition_id == condition_id, CrawlSnapshot.status == "success")
            .order_by(CrawlSnapshot.id.desc())
            .limit(1)
        )
        if not latest:
            conditions.append(Video.id == -1)
        else:
            ids_subquery = select(RankingItem.video_id).where(RankingItem.snapshot_id == latest.id, RankingItem.rank.is_not(None))
            conditions.append(Video.id.in_(ids_subquery))
    if has_video is not None:
        has_video_exists = select(VideoFile.id).where(
            VideoFile.video_id == Video.id,
            VideoFile.kind == "video",
            VideoFile.status == "downloaded",
        ).exists()
        conditions.append(has_video_exists if has_video else ~has_video_exists)
    if ids.strip():
        parsed_ids = [int(value) for value in ids.split(",") if value.strip().isdigit()]
        conditions.append(Video.id.in_(parsed_ids) if parsed_ids else Video.id == -1)
    return conditions


def _video_order(sort: str):
    order_map = {
        "last_seen": Video.last_seen_at.desc(),
        "first_seen": Video.first_seen_at.desc(),
        "run_score": Video.run_score.desc(),
        "likes": Video.like_count.desc(),
        "delivery_days": Video.delivery_days.desc(),
    }
    return order_map.get(sort, Video.last_seen_at.desc())


@router.get("/videos")
def list_videos(
    search: str = Query(default="", max_length=120),
    deleted: bool = Query(default=False),
    condition_id: int | None = Query(default=None),
    sort: str = Query(default="last_seen"),
    has_video: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=48, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    conditions = _video_filter_conditions(db, search=search, deleted=deleted, condition_id=condition_id, has_video=has_video)
    order = _video_order(sort)
    count_query = select(func.count(Video.id)).where(*conditions)
    total = db.scalar(count_query) or 0
    rows = list(db.scalars(select(Video).where(*conditions).order_by(order, Video.id.desc()).offset((page - 1) * page_size).limit(page_size)).all())
    items = []
    for video in rows:
        data = video_to_dict(video)
        best_rank = db.scalar(select(func.min(RankingItem.rank)).where(RankingItem.video_id == video.id, RankingItem.rank.is_not(None)))
        data["best_rank"] = best_rank
        latest_rank_row = db.scalar(select(RankingItem).where(RankingItem.video_id == video.id, RankingItem.rank.is_not(None)).order_by(RankingItem.snapshot_id.desc()).limit(1))
        data["latest_rank"] = latest_rank_row.rank if latest_rank_row else None
        data["latest_change_type"] = latest_rank_row.change_type if latest_rank_row else None
        items.append(data)
    return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": (total + page_size - 1) // page_size if total else 0}


@router.get("/videos/export")
def export_videos(
    format: str = Query(default="csv"),
    deleted: bool = Query(default=False),
    search: str = Query(default="", max_length=120),
    condition_id: int | None = Query(default=None),
    has_video: bool | None = Query(default=None),
    ids: str = Query(default="", max_length=4000),
    sort: str = Query(default="last_seen"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    conditions = _video_filter_conditions(db, search=search, deleted=deleted, condition_id=condition_id, has_video=has_video, ids=ids)
    videos = list(db.scalars(select(Video).where(*conditions).order_by(_video_order(sort), Video.id.desc())).all())
    if format.lower() == "json":
        import json

        payload = json.dumps([video_to_dict(video) for video in videos], ensure_ascii=False, indent=2)
        return Response(content=payload, media_type="application/json; charset=utf-8", headers={"Content-Disposition": "attachment; filename=video-library.json"})
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["ID", "平台视频ID", "标题", "账号", "粉丝数", "跑量分", "投放天数", "投放周期", "点赞", "评论", "分享", "抖音链接", "有视频文件", "有封面", "首次发现", "最近发现", "删除时间", "删除原因"])
    for video in videos:
        data = video_to_dict(video)
        writer.writerow([
            video.id,
            video.platform_video_id,
            video.title,
            video.author_name,
            video.followers_text,
            video.run_score,
            video.delivery_days,
            video.delivery_period,
            video.like_count,
            video.comment_count,
            video.share_count,
            video.source_url,
            "是" if data["has_video"] else "否",
            "是" if data["has_cover"] else "否",
            iso_utc(video.first_seen_at),
            iso_utc(video.last_seen_at),
            iso_utc(video.deleted_at),
            video.delete_reason,
        ])
    content = ("\ufeff" + stream.getvalue()).encode("utf-8")
    return Response(content=content, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=video-library.csv"})


def _bulk_videos(db: Session, ids: list[int]) -> list[Video]:
    unique = sorted(set(int(item) for item in ids))
    if not unique:
        return []
    return list(db.scalars(select(Video).where(Video.id.in_(unique))).all())


@router.post("/videos/bulk-delete")
def bulk_delete_videos(payload: VideoIdsIn, reason: str = Query(default="", max_length=500), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    videos = _bulk_videos(db, payload.ids)
    changed = 0
    for video in videos:
        if video.deleted_at is None:
            video.deleted_at = utcnow()
            video.deleted_by_id = user.id
            video.delete_reason = reason.strip()
            changed += 1
    audit(db, user, "bulk_soft_delete_video", "video", ",".join(str(v.id) for v in videos), {"count": changed, "reason": reason})
    db.commit()
    return {"ok": True, "changed": changed, "message": f"已移入回收站 {changed} 条作品；再次抓取不会自动恢复"}


@router.post("/videos/restore")
def restore_videos(payload: VideoIdsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    videos = _bulk_videos(db, payload.ids)
    changed = 0
    for video in videos:
        if video.deleted_at is not None:
            video.deleted_at = None
            video.deleted_by_id = None
            video.delete_reason = ""
            changed += 1
    audit(db, user, "restore_video", "video", ",".join(str(v.id) for v in videos), {"count": changed})
    db.commit()
    return {"ok": True, "changed": changed, "message": f"已恢复 {changed} 条作品"}


@router.post("/videos/purge")
def purge_videos(payload: VideoIdsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    videos = _bulk_videos(db, payload.ids)
    active_ids = [video.id for video in videos if video.deleted_at is None]
    if active_ids:
        raise HTTPException(status_code=409, detail="只能彻底删除回收站中的作品，请先移入回收站")
    ids = [video.id for video in videos]
    for video in videos:
        purge_video(db, video)
    audit(db, user, "purge_video", "video", ",".join(str(i) for i in ids), {"count": len(ids)})
    db.commit()
    return {"ok": True, "purged": len(ids), "message": f"已彻底删除 {len(ids)} 条作品及本地文件"}


@router.get("/videos/{video_id}")
def get_video(video_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    video = db.get(Video, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="作品不存在")
    return {"video": video_detail_dict(db, video)}


@router.delete("/videos/{video_id}")
def delete_video(video_id: int, payload: DeleteVideoIn | None = Body(default=None), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    video = db.get(Video, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="作品不存在")
    was_deleted = video.deleted_at is not None
    if not was_deleted:
        video.deleted_at = utcnow()
        video.deleted_by_id = user.id
        video.delete_reason = (payload.reason if payload else "").strip()
    audit(db, user, "soft_delete_video", "video", video.id, {"reason": video.delete_reason})
    db.commit()
    return {"ok": True, "message": "已移入回收站；后续再次抓取也不会自动恢复" if not was_deleted else "作品已在回收站中"}


@router.get("/media/{video_id}/{kind}")
def get_media(video_id: int, kind: str, download: bool = Query(default=False), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if kind not in {"video", "cover"}:
        raise HTTPException(status_code=404, detail="媒体类型不存在")
    video = db.get(Video, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="作品不存在")
    files = [item for item in video.files if item.kind == kind and item.status == "downloaded" and item.local_path]
    files.sort(key=lambda item: (item.is_current, item.id or 0), reverse=True)
    for row in files:
        path = resolve_local_path(row.local_path)
        if path and path.exists():
            filename = safe_filename(f"{video.author_name}_{video.title}_{kind}", fallback=f"{kind}_{video.id}") + path.suffix
            headers = {"Accept-Ranges": "bytes", "Cache-Control": "private, max-age=3600"}
            if download:
                headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(filename)}"
            return FileResponse(path, media_type=row.mime_type or None, headers=headers)
    raise HTTPException(status_code=404, detail="本地文件不存在或下载失败")


@router.get("/schedules")
def list_schedules(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = list(db.scalars(select(ScheduledTask).order_by(ScheduledTask.id.desc())).all())
    return {"items": [schedule_to_dict(task) for task in rows], "min_interval_minutes": settings.scheduler_min_interval_minutes}


@router.post("/schedules")
def create_schedule(payload: ScheduleIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    condition = _active_condition(db, payload.condition_id)
    if payload.interval_minutes < settings.scheduler_min_interval_minutes:
        raise HTTPException(status_code=422, detail=f"定时抓取间隔最低 {settings.scheduler_min_interval_minutes} 分钟，避免高频请求")
    task = ScheduledTask(name=payload.name.strip(), condition_id=condition.id, enabled=payload.enabled, interval_minutes=payload.interval_minutes, next_run_at=utcnow() + timedelta(minutes=payload.interval_minutes), created_by_id=user.id)
    db.add(task)
    db.flush()
    audit(db, user, "create_schedule", "schedule", task.id, {"condition_id": condition.id, "interval_minutes": task.interval_minutes})
    db.commit()
    return {"schedule": schedule_to_dict(task), "message": "定时任务已创建"}


@router.put("/schedules/{schedule_id}")
def update_schedule(schedule_id: int, payload: ScheduleUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    task = db.get(ScheduledTask, schedule_id)
    if not task:
        raise HTTPException(status_code=404, detail="定时任务不存在")
    if payload.name is not None:
        task.name = payload.name.strip()
    if payload.interval_minutes is not None:
        if payload.interval_minutes < settings.scheduler_min_interval_minutes:
            raise HTTPException(status_code=422, detail=f"定时抓取间隔最低 {settings.scheduler_min_interval_minutes} 分钟")
        task.interval_minutes = payload.interval_minutes
        task.next_run_at = utcnow() + timedelta(minutes=payload.interval_minutes)
    if payload.enabled is not None:
        task.enabled = payload.enabled
        if payload.enabled and (task.next_run_at is None or task.next_run_at <= utcnow()):
            task.next_run_at = utcnow() + timedelta(minutes=task.interval_minutes)
    task.updated_at = utcnow()
    audit(db, user, "update_schedule", "schedule", task.id, {"enabled": task.enabled, "interval_minutes": task.interval_minutes})
    db.commit()
    return {"schedule": schedule_to_dict(task), "message": "定时任务已更新"}


@router.delete("/schedules/{schedule_id}")
def delete_schedule(schedule_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    task = db.get(ScheduledTask, schedule_id)
    if not task:
        raise HTTPException(status_code=404, detail="定时任务不存在")
    audit(db, user, "delete_schedule", "schedule", task.id, {"name": task.name})
    db.delete(task)
    db.commit()
    return {"ok": True, "message": "定时任务已删除"}


@router.post("/schedules/{schedule_id}/run")
def run_schedule_now(schedule_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    task = db.get(ScheduledTask, schedule_id)
    if not task:
        raise HTTPException(status_code=404, detail="定时任务不存在")
    try:
        check_real_crawl_gate(db)
    except CrawlGateRejected as exc:
        raise HTTPException(status_code=429, detail={"message": exc.message, "code": exc.code, **exc.details}) from exc
    job = scheduler_service.enqueue_task(db, task, trigger="schedule", user_id=user.id)
    if not job:
        raise HTTPException(status_code=409, detail="对应条件已删除，定时任务无法执行")
    audit(db, user, "run_schedule_now", "schedule", task.id, {"job_id": job.id})
    db.commit()
    return {"job": job_to_dict(job), "message": "定时任务已立即入队"}

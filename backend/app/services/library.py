from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, object_session

from ..config import settings
from ..models import CrawlJob, CrawlSnapshot, MetricHistory, RankingItem, Video, VideoFile
from ..utils import iso_utc, parse_count, sha256_bytes, utcnow
from .filters import default_schema


def _relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(settings.data_dir.resolve()).as_posix()
    except Exception:
        return path.as_posix()


def resolve_local_path(relative_path: str) -> Path | None:
    if not relative_path:
        return None
    candidate = (settings.data_dir / relative_path).resolve()
    try:
        candidate.relative_to(settings.data_dir.resolve())
    except Exception:
        return None
    return candidate


def _metrics_from_video(video: Video) -> dict[str, Any]:
    return {
        "run_score": video.run_score,
        "followers_text": video.followers_text,
        "followers_value": video.followers_value,
        "delivery_days": video.delivery_days,
        "delivery_period": video.delivery_period,
        "like_count": video.like_count,
        "comment_count": video.comment_count,
        "share_count": video.share_count,
    }


def _current_file(video: Video, kind: str) -> VideoFile | None:
    session = object_session(video)
    if session is not None:
        candidates = list(
            session.scalars(
                select(VideoFile).where(VideoFile.video_id == video.id, VideoFile.kind == kind)
            ).all()
        )
    else:
        candidates = [item for item in video.files if item.kind == kind]
    current = [item for item in candidates if item.is_current]
    if current:
        return sorted(current, key=lambda item: item.id or 0, reverse=True)[0]
    if candidates:
        return sorted(candidates, key=lambda item: item.id or 0, reverse=True)[0]
    return None


def video_to_dict(video: Video, *, rank_info: dict[str, Any] | None = None) -> dict[str, Any]:
    cover = _current_file(video, "cover")
    media = _current_file(video, "video")
    result = {
        "id": video.id,
        "platform": video.platform,
        "platform_video_id": video.platform_video_id,
        "title": video.title,
        "author_name": video.author_name,
        "author_url": video.author_url,
        "author_avatar_url": video.author_avatar_url,
        "followers_text": video.followers_text,
        "followers_value": video.followers_value,
        "run_score": video.run_score,
        "delivery_days": video.delivery_days,
        "delivery_period": video.delivery_period,
        "like_count": video.like_count,
        "comment_count": video.comment_count,
        "share_count": video.share_count,
        "cover_url": video.cover_url,
        "source_url": video.source_url,
        "first_seen_at": iso_utc(video.first_seen_at),
        "last_seen_at": iso_utc(video.last_seen_at),
        "deleted_at": iso_utc(video.deleted_at),
        "delete_reason": video.delete_reason,
        "files": {
            "cover": {
                "status": cover.status if cover else "missing",
                "url": f"/api/media/{video.id}/cover" if cover and cover.status == "downloaded" else None,
                "size_bytes": cover.size_bytes if cover else 0,
                "sha256": cover.sha256 if cover else "",
                "error": cover.error_message if cover else "尚未保存封面",
                "duplicate_of_video_id": cover.duplicate_of_video_id if cover else None,
            },
            "video": {
                "status": media.status if media else "missing",
                "url": f"/api/media/{video.id}/video" if media and media.status == "downloaded" else None,
                "size_bytes": media.size_bytes if media else 0,
                "sha256": media.sha256 if media else "",
                "error": media.error_message if media else "尚未保存视频文件",
                "duplicate_of_video_id": media.duplicate_of_video_id if media else None,
            },
        },
        "has_video": bool(media and media.status == "downloaded"),
        "has_cover": bool(cover and cover.status == "downloaded"),
    }
    if rank_info:
        result.update(rank_info)
    return result


def archive_file(db: Session, video: Video, kind: str, temp_info: dict[str, Any], remote_url: str) -> VideoFile | None:
    existing_current = list(
        db.scalars(
            select(VideoFile).where(
                VideoFile.video_id == video.id,
                VideoFile.kind == kind,
                VideoFile.is_current.is_(True),
            )
        ).all()
    )
    if not temp_info or not temp_info.get("ok"):
        if existing_current:
            return existing_current[0]
        row = VideoFile(
            video_id=video.id,
            kind=kind,
            remote_url=remote_url or "",
            status="failed",
            is_current=True,
            error_message=(temp_info or {}).get("error", "未下载成功"),
            downloaded_at=None,
        )
        db.add(row)
        return row

    temp_path = Path(temp_info.get("path") or "")
    if not temp_path.exists():
        return None
    sha = temp_info.get("sha256") or sha256_bytes(temp_path.read_bytes())
    ext = temp_info.get("ext") or ".mp4"
    duplicate = db.scalar(
        select(VideoFile).where(
            VideoFile.kind == kind,
            VideoFile.status == "downloaded",
            VideoFile.sha256 == sha,
            VideoFile.video_id != video.id,
        ).order_by(VideoFile.id.asc())
    )
    duplicate_of_video_id = None
    if duplicate:
        duplicate_path = resolve_local_path(duplicate.local_path)
        if duplicate_path and duplicate_path.exists():
            local_path = duplicate.local_path
            duplicate_of_video_id = duplicate.video_id
            try:
                temp_path.unlink(missing_ok=True)
            except Exception:
                pass
        else:
            duplicate = None
    if not duplicate:
        video_dir = settings.media_dir / str(video.id)
        video_dir.mkdir(parents=True, exist_ok=True)
        target = video_dir / f"{kind}_{sha[:12]}{ext}"
        if target.exists():
            try:
                if sha256_bytes(target.read_bytes()) == sha:
                    temp_path.unlink(missing_ok=True)
                else:
                    target = video_dir / f"{kind}_{sha[:12]}_{int(utcnow().timestamp())}{ext}"
                    shutil.move(str(temp_path), str(target))
            except Exception:
                shutil.move(str(temp_path), str(target))
        else:
            shutil.move(str(temp_path), str(target))
        local_path = _relative(target)

    for old in existing_current:
        old.is_current = False
    row = VideoFile(
        video_id=video.id,
        kind=kind,
        remote_url=remote_url or "",
        local_path=local_path,
        mime_type=temp_info.get("mime_type", ""),
        size_bytes=int(temp_info.get("size_bytes") or 0),
        sha256=sha,
        status="downloaded",
        is_current=True,
        duplicate_of_video_id=duplicate_of_video_id,
        downloaded_at=utcnow(),
    )
    db.add(row)
    db.flush()
    db.refresh(video)
    return row


def upsert_video_from_item(db: Session, item: dict[str, Any], snapshot: CrawlSnapshot, now: datetime) -> tuple[Video, bool]:
    identifier = str(item.get("platform_video_id") or "").strip()
    if not identifier:
        raise ValueError("抓取结果缺少平台视频 ID")
    video = db.scalar(select(Video).where(Video.platform == "douyin", Video.platform_video_id == identifier))
    if not video:
        video = Video(platform="douyin", platform_video_id=identifier, first_seen_at=now, created_at=now)
        db.add(video)
        db.flush()
    video.title = item.get("title", "") or video.title or ""
    video.author_name = item.get("author_name", "") or video.author_name or ""
    video.author_url = item.get("author_url", "") or video.author_url or ""
    video.author_avatar_url = item.get("author_avatar_url", "") or video.author_avatar_url or ""
    video.followers_text = item.get("followers_text", "") or video.followers_text or ""
    video.followers_value = int(item.get("followers_value") or 0)
    video.run_score = float(item.get("run_score") or 0)
    video.delivery_days = int(item.get("delivery_days") or 0)
    video.delivery_period = item.get("delivery_period", "") or video.delivery_period or ""
    video.like_count = int(item.get("like_count") or 0)
    video.comment_count = int(item.get("comment_count") or 0)
    video.share_count = int(item.get("share_count") or 0)
    video.cover_url = item.get("cover_url", "") or video.cover_url or ""
    video.source_url = item.get("source_url", "") or video.source_url or ""
    raw = dict(item.get("raw") or {})
    raw["media_capture"] = item.get("media_capture") or {}
    raw["like_text"] = item.get("like_text", "")
    raw["comment_text"] = item.get("comment_text", "")
    raw["share_text"] = item.get("share_text", "")
    video.raw = raw
    video.last_seen_at = now
    video.updated_at = now
    # Preserve deleted_at / deleted_by_id / delete_reason: a soft-deleted video is never
    # automatically restored by a later crawl.
    db.flush()

    archive_file(db, video, "cover", item.get("_cover_file") or {}, video.cover_url)
    archive_file(db, video, "video", item.get("_video_file") or {}, item.get("media_capture", {}).get("mp4_url", ""))
    db.add(MetricHistory(video_id=video.id, snapshot_id=snapshot.id, metrics=_metrics_from_video(video), captured_at=now))
    db.flush()
    return video, video.deleted_at is not None


def persist_crawl_result(db: Session, condition_id: int, job: CrawlJob, result: dict[str, Any]) -> CrawlSnapshot:
    now = utcnow()
    previous = db.scalar(
        select(CrawlSnapshot)
        .where(CrawlSnapshot.condition_id == condition_id, CrawlSnapshot.status == "success")
        .order_by(CrawlSnapshot.id.desc())
        .limit(1)
    )
    previous_items = list(db.scalars(select(RankingItem).where(RankingItem.snapshot_id == previous.id)).all()) if previous else []
    previous_rank_by_video = {item.video_id: item.rank for item in previous_items if item.rank is not None}

    snapshot = CrawlSnapshot(
        job_id=job.id,
        condition_id=condition_id,
        captured_at=now,
        total_results=int(result.get("total_results") or 0),
        status="success",
        filters_snapshot=result.get("filters_applied") or {},
        summary={},
    )
    db.add(snapshot)
    db.flush()

    current_ids: set[int] = set()
    items = result.get("items") or []
    new_count = retained_count = 0
    moved_up = moved_down = suppressed_count = 0
    video_ok = video_failed = cover_ok = cover_failed = 0
    for raw_item in items[:10]:
        video, suppressed = upsert_video_from_item(db, raw_item, snapshot, now)
        current_ids.add(video.id)
        previous_rank = previous_rank_by_video.get(video.id)
        if previous_rank is None:
            change_type = "new"
            new_count += 1
        else:
            change_type = "retained"
            retained_count += 1
            if raw_item["rank"] < previous_rank:
                moved_up += 1
            elif raw_item["rank"] > previous_rank:
                moved_down += 1
        if suppressed:
            suppressed_count += 1
        video_result = raw_item.get("_video_file") or {}
        cover_result = raw_item.get("_cover_file") or {}
        if video_result.get("ok"):
            video_ok += 1
        else:
            video_failed += 1
        if cover_result.get("ok"):
            cover_ok += 1
        else:
            cover_failed += 1
        db.add(
            RankingItem(
                snapshot_id=snapshot.id,
                video_id=video.id,
                rank=int(raw_item["rank"]),
                previous_rank=previous_rank,
                change_type=change_type,
                suppressed=suppressed,
                metrics=_metrics_from_video(video),
            )
        )

    dropped_count = 0
    dropped_suppressed = 0
    for previous_item in previous_items:
        if previous_item.rank is None or previous_item.video_id in current_ids:
            continue
        dropped_count += 1
        video = db.get(Video, previous_item.video_id)
        was_suppressed = bool(video and video.deleted_at)
        if was_suppressed:
            dropped_suppressed += 1
        db.add(
            RankingItem(
                snapshot_id=snapshot.id,
                video_id=previous_item.video_id,
                rank=None,
                previous_rank=previous_item.rank,
                change_type="dropped",
                suppressed=was_suppressed,
                metrics=previous_item.metrics or {},
            )
        )

    snapshot.summary = {
        "top_n": len(items[:10]),
        "new_count": new_count,
        "retained_count": retained_count,
        "dropped_count": dropped_count,
        "moved_up": moved_up,
        "moved_down": moved_down,
        "suppressed_deleted_count": suppressed_count + dropped_suppressed,
        "suppressed_current_count": suppressed_count,
        "suppressed_dropped_count": dropped_suppressed,
        "video_downloaded": video_ok,
        "video_failed": video_failed,
        "cover_downloaded": cover_ok,
        "cover_failed": cover_failed,
        "previous_snapshot_id": previous.id if previous else None,
        "total_results": snapshot.total_results,
        "search_response_count": int(result.get("search_response_count") or 0),
    }
    job.downloaded_items = video_ok
    job.total_items = len(items[:10])
    db.flush()
    return snapshot


def snapshot_to_dict(db: Session, snapshot: CrawlSnapshot, *, include_all_ranks: bool = True) -> dict[str, Any]:
    items = list(db.scalars(select(RankingItem).where(RankingItem.snapshot_id == snapshot.id)).all())
    items.sort(key=lambda item: (item.rank is None, item.rank or 999, item.previous_rank or 999, item.id))
    payload_items = []
    for item in items:
        if not include_all_ranks and item.rank is None:
            continue
        video = db.get(Video, item.video_id)
        if not video:
            continue
        rank_info = {
            "ranking_item_id": item.id,
            "rank": item.rank,
            "previous_rank": item.previous_rank,
            "change_type": item.change_type,
            "rank_delta": (item.previous_rank - item.rank) if item.rank and item.previous_rank else None,
            "suppressed": item.suppressed,
            "metrics": item.metrics or {},
        }
        payload_items.append({"id": item.id, "video": video_to_dict(video, rank_info=rank_info), **rank_info})
    return {
        "id": snapshot.id,
        "job_id": snapshot.job_id,
        "condition_id": snapshot.condition_id,
        "captured_at": iso_utc(snapshot.captured_at),
        "total_results": snapshot.total_results,
        "status": snapshot.status,
        "summary": snapshot.summary or {},
        "items": payload_items,
        "ranked": [item for item in payload_items if item.get("rank") is not None],
        "dropped": [item for item in payload_items if item.get("rank") is None],
    }


def purge_video(db: Session, video: Video) -> None:
    if video.deleted_at is None:
        raise ValueError("只能彻底删除回收站中的作品")
    video_id = video.id
    file_rows = list(db.scalars(select(VideoFile).where(VideoFile.video_id == video_id)).all())
    paths = [item.local_path for item in file_rows if item.local_path]
    db.delete(video)
    db.flush()
    for relative in paths:
        remaining = db.scalar(select(func.count(VideoFile.id)).where(VideoFile.local_path == relative))
        if remaining:
            continue
        path = resolve_local_path(relative)
        if path and path.exists():
            try:
                path.unlink()
            except Exception:
                pass
    # A duplicate-of file can live in this video's directory while another
    # VideoFile row still references it. Only remove the directory when no
    # remaining file record points underneath it.
    dir_prefix = f"media/{video_id}/"
    remaining_in_dir = db.scalar(
        select(func.count(VideoFile.id)).where(VideoFile.local_path.like(dir_prefix + "%"))
    )
    if not remaining_in_dir:
        video_dir = settings.media_dir / str(video.id)
        try:
            if video_dir.exists():
                shutil.rmtree(video_dir, ignore_errors=True)
        except Exception:
            pass

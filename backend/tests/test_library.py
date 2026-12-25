from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select

from app.config import settings
from app.models import Condition, CrawlJob, MetricHistory, RankingItem, Video, VideoFile
from app.services.library import (
    archive_file,
    persist_crawl_result,
    purge_video,
    resolve_local_path,
    snapshot_to_dict,
)
from app.utils import sha256_bytes, utcnow


def _condition_job(db, label: str):
    condition = Condition(name=f"测试条件-{label}", filters={}, fingerprint=f"fingerprint-{label}", owner_id=None)
    db.add(condition)
    db.flush()
    job = CrawlJob(condition_id=condition.id, trigger="manual", status="running", stage="测试")
    db.add(job)
    db.flush()
    return condition, job


def _item(video_id: str, rank: int, title: str, score: float = 0) -> dict:
    return {
        "rank": rank,
        "platform": "douyin",
        "platform_video_id": video_id,
        "title": title,
        "author_name": f"账号-{video_id}",
        "author_url": f"https://example.test/author/{video_id}",
        "author_avatar_url": "",
        "followers_text": "粉丝数: 100",
        "followers_value": 100,
        "run_score": score,
        "delivery_days": 3,
        "delivery_period": "12/22-12/24",
        "like_count": 10,
        "comment_count": 2,
        "share_count": 1,
        "like_text": "10",
        "comment_text": "2",
        "share_text": "1",
        "cover_url": f"https://example.test/{video_id}.webp",
        "source_url": f"https://www.douyin.com/video/{video_id}",
        "publish_date": "",
        "duration_seconds": 0,
        "raw": {},
        "media_capture": {},
        "_video_file": {"ok": False, "error": "单元测试未下载视频"},
        "_cover_file": {"ok": False, "error": "单元测试未下载封面"},
    }


def _result(label: str, items: list[dict], total: int = 100) -> dict:
    return {
        "filters_applied": {"category": "食品饮料", "date_range": "近7天"},
        "total_results": total,
        "items": items,
        "captured_at": "2026-12-24T00:00:00Z",
        "incoming_dir": "",
        "search_response_count": 1,
    }


def test_two_snapshots_produce_new_retained_dropped_and_rank_changes(db_session):
    condition, job1 = _condition_job(db_session, "snapshot")
    first = persist_crawl_result(
        db_session,
        condition.id,
        job1,
        _result("first", [_item("video-a", 1, "A"), _item("video-b", 2, "B"), _item("video-c", 3, "C")]),
    )
    db_session.commit()
    job2 = CrawlJob(condition_id=condition.id, trigger="manual", status="running", stage="测试")
    db_session.add(job2)
    db_session.flush()
    second = persist_crawl_result(
        db_session,
        condition.id,
        job2,
        _result("second", [_item("video-b", 1, "B", 9), _item("video-d", 2, "D"), _item("video-a", 3, "A", 8)], total=90),
    )
    db_session.commit()

    assert first.filters_snapshot == {"category": "食品饮料", "date_range": "近7天"}
    assert second.filters_snapshot == {"category": "食品饮料", "date_range": "近7天"}
    assert second.summary["new_count"] == 1
    assert second.summary["retained_count"] == 2
    assert second.summary["dropped_count"] == 1
    assert second.summary["moved_up"] == 1
    assert second.summary["moved_down"] == 1
    assert second.summary["top_n"] == 3
    assert second.summary["previous_snapshot_id"] == first.id
    assert second.summary["search_response_count"] == 1
    assert first.summary["search_response_count"] == 1
    assert db_session.scalar(select(func.count(Video.id))) == 4
    assert db_session.scalar(select(func.count(MetricHistory.id))) == 6

    rows = list(db_session.scalars(select(RankingItem).where(RankingItem.snapshot_id == second.id)).all())
    by_video = {}
    for row in rows:
        video = db_session.get(Video, row.video_id)
        by_video[video.platform_video_id] = row
    assert by_video["video-b"].rank == 1 and by_video["video-b"].previous_rank == 2
    assert by_video["video-b"].change_type == "retained"
    assert by_video["video-a"].rank == 3 and by_video["video-a"].previous_rank == 1
    assert by_video["video-a"].change_type == "retained"
    assert by_video["video-d"].rank == 2 and by_video["video-d"].previous_rank is None
    assert by_video["video-d"].change_type == "new"
    assert by_video["video-c"].rank is None and by_video["video-c"].previous_rank == 3
    assert by_video["video-c"].change_type == "dropped"

    payload = snapshot_to_dict(db_session, second)
    assert len(payload["ranked"]) == 3
    assert len(payload["dropped"]) == 1
    assert payload["dropped"][0]["video"]["platform_video_id"] == "video-c"


def test_same_platform_video_id_updates_instead_of_duplicating(db_session):
    condition, job1 = _condition_job(db_session, "dedup")
    persist_crawl_result(db_session, condition.id, job1, _result("first", [_item("same-video", 1, "旧标题", 10)]))
    db_session.commit()
    job2 = CrawlJob(condition_id=condition.id, trigger="manual", status="running", stage="测试")
    db_session.add(job2)
    db_session.flush()
    persist_crawl_result(db_session, condition.id, job2, _result("second", [_item("same-video", 1, "新标题", 20)]))
    db_session.commit()

    videos = list(db_session.scalars(select(Video)).all())
    assert len(videos) == 1
    assert videos[0].title == "新标题"
    assert videos[0].run_score == 20
    assert db_session.scalar(select(func.count(MetricHistory.id))) == 2


def test_soft_deleted_video_is_not_restored_by_later_crawl(db_session):
    condition, job1 = _condition_job(db_session, "deleted")
    persist_crawl_result(db_session, condition.id, job1, _result("first", [_item("deleted-video", 1, "删除前标题")]))
    db_session.commit()
    video = db_session.scalar(select(Video).where(Video.platform_video_id == "deleted-video"))
    video.deleted_at = utcnow()
    video.delete_reason = "运营删除"
    db_session.commit()

    job2 = CrawlJob(condition_id=condition.id, trigger="manual", status="running", stage="测试")
    db_session.add(job2)
    db_session.flush()
    snapshot = persist_crawl_result(db_session, condition.id, job2, _result("second", [_item("deleted-video", 1, "删除后新标题")]))
    db_session.commit()

    db_session.expire_all()
    video = db_session.scalar(select(Video).where(Video.platform_video_id == "deleted-video"))
    assert video is not None
    assert video.title == "删除后新标题"
    assert video.deleted_at is not None
    assert video.delete_reason == "运营删除"
    assert snapshot.summary["suppressed_deleted_count"] == 1
    assert snapshot.summary["suppressed_current_count"] == 1
    ranking = db_session.scalar(select(RankingItem).where(RankingItem.snapshot_id == snapshot.id))
    assert ranking.suppressed is True


def test_hash_duplicate_reuses_file_and_failed_download_keeps_current(db_session, tmp_path: Path):
    first = Video(platform="douyin", platform_video_id="hash-a", title="A")
    second = Video(platform="douyin", platform_video_id="hash-b", title="B")
    db_session.add_all([first, second])
    db_session.flush()
    body = b"same-video-bytes" * 100
    digest = sha256_bytes(body)
    temp_a = tmp_path / "a.mp4"
    temp_b = tmp_path / "b.mp4"
    temp_a.write_bytes(body)
    temp_b.write_bytes(body)
    file_a = archive_file(
        db_session,
        first,
        "video",
        {"ok": True, "path": str(temp_a), "sha256": digest, "size_bytes": len(body), "mime_type": "video/mp4", "ext": ".mp4"},
        "https://cdn.example/a.mp4",
    )
    db_session.commit()
    file_b = archive_file(
        db_session,
        second,
        "video",
        {"ok": True, "path": str(temp_b), "sha256": digest, "size_bytes": len(body), "mime_type": "video/mp4", "ext": ".mp4"},
        "https://cdn.example/b.mp4",
    )
    db_session.commit()

    assert file_a.local_path == file_b.local_path
    assert file_b.duplicate_of_video_id == first.id
    assert (settings.data_dir / file_a.local_path).exists()
    assert not temp_b.exists()

    before_path = file_a.local_path
    failed = archive_file(db_session, first, "video", {"ok": False, "error": "下载失败"}, "https://cdn.example/a.mp4")
    db_session.commit()
    assert failed.local_path == before_path
    assert failed.status == "downloaded"
    assert (settings.data_dir / before_path).exists()


def test_purge_shared_file_waits_for_last_reference(db_session, tmp_path: Path):
    first = Video(platform="douyin", platform_video_id="purge-a", title="A")
    second = Video(platform="douyin", platform_video_id="purge-b", title="B")
    db_session.add_all([first, second])
    db_session.flush()
    body = b"shared-purge-bytes" * 50
    temp = tmp_path / "shared.mp4"
    temp.write_bytes(body)
    info = {"ok": True, "path": str(temp), "sha256": sha256_bytes(body), "size_bytes": len(body), "mime_type": "video/mp4", "ext": ".mp4"}
    file_a = archive_file(db_session, first, "video", info, "https://cdn.example/shared.mp4")
    db_session.commit()
    second_temp = tmp_path / "shared-b.mp4"
    second_temp.write_bytes(body)
    file_b = archive_file(db_session, second, "video", dict(info, path=str(second_temp)), "https://cdn.example/shared.mp4")
    db_session.commit()
    shared_path = settings.data_dir / file_a.local_path
    assert shared_path.exists()
    assert file_b.local_path == file_a.local_path

    first.deleted_at = utcnow()
    second.deleted_at = utcnow()
    db_session.commit()
    purge_video(db_session, first)
    db_session.commit()
    assert shared_path.exists()
    assert db_session.scalar(select(func.count(VideoFile.id)).where(VideoFile.local_path == file_a.local_path)) == 1

    purge_video(db_session, second)
    db_session.commit()
    assert not shared_path.exists()
    assert db_session.scalar(select(func.count(VideoFile.id)).where(VideoFile.local_path == file_a.local_path)) == 0


def test_resolve_local_path_rejects_traversal_and_accepts_internal_path():
    assert resolve_local_path("../outside.txt") is None
    assert resolve_local_path("C:/Windows/system32") is None
    inside = resolve_local_path("media/inside.txt")
    assert inside is not None
    assert inside.is_relative_to(settings.data_dir.resolve())

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select

from app.config import settings
from app.models import Condition, CrawlJob, Video, VideoFile
from app.services.library import persist_crawl_result
from app.utils import sha256_bytes


def _seed_snapshot(db, label: str, items: list[dict]):
    condition = Condition(name=f"接口条件-{label}", filters={"category": "食品饮料"}, fingerprint=f"api-fingerprint-{label}", owner_id=None)
    db.add(condition)
    db.flush()
    job = CrawlJob(condition_id=condition.id, trigger="manual", status="success", stage="完成")
    db.add(job)
    db.flush()
    snapshot = persist_crawl_result(
        db,
        condition.id,
        job,
        {
            "filters_applied": {"category": "食品饮料"},
            "total_results": 50,
            "items": items,
            "captured_at": "2026-12-24T00:00:00Z",
            "incoming_dir": "",
            "search_response_count": 1,
        },
    )
    db.commit()
    return condition, job, snapshot


def _item(video_id: str, rank: int, title: str, score: float = 50) -> dict:
    return {
        "rank": rank,
        "platform": "douyin",
        "platform_video_id": video_id,
        "title": title,
        "author_name": f"作者-{video_id}",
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
        "_video_file": {"ok": False, "error": "接口测试未下载视频"},
        "_cover_file": {"ok": False, "error": "接口测试未下载封面"},
    }


def test_ranking_returns_latest_snapshot_history_and_dropped(registered_client, db_session):
    condition, _job, snapshot = _seed_snapshot(db_session, "rank", [_item("rank-a", 1, "A"), _item("rank-b", 2, "B")])
    response = registered_client.get(f"/api/ranking?condition_id={condition.id}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["snapshot"]["id"] == snapshot.id
    assert len(payload["snapshot"]["ranked"]) == 2
    assert payload["snapshot"]["dropped"] == []
    assert len(payload["history"]) == 1
    assert payload["condition"]["id"] == condition.id


def test_video_list_detail_soft_delete_restore_and_purge(registered_client, db_session):
    _condition, _job, _snapshot = _seed_snapshot(db_session, "library", [_item("library-a", 1, "库内作品")])
    video = db_session.scalar(select(Video).where(Video.platform_video_id == "library-a"))
    listed = registered_client.get("/api/videos?search=库内作品")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["platform_video_id"] == "library-a"

    detail = registered_client.get(f"/api/videos/{video.id}")
    assert detail.status_code == 200
    payload = detail.json()["video"]
    assert payload["platform_video_id"] == "library-a"
    assert "files" in payload and "rank_history" in payload and "metric_history" in payload

    deleted = registered_client.request("DELETE", f"/api/videos/{video.id}", json={"reason": "接口测试删除"})
    assert deleted.status_code == 200
    assert registered_client.get("/api/videos").json()["total"] == 0
    assert registered_client.get("/api/videos?deleted=true").json()["total"] == 1

    restored = registered_client.post("/api/videos/restore", json={"ids": [video.id]})
    assert restored.status_code == 200
    assert registered_client.get("/api/videos").json()["total"] == 1

    assert registered_client.post("/api/videos/purge", json={"ids": [video.id]}).status_code == 409
    assert registered_client.request("DELETE", f"/api/videos/{video.id}", json={"reason": "再次删除"}).status_code == 200
    purged = registered_client.post("/api/videos/purge", json={"ids": [video.id]})
    assert purged.status_code == 200
    assert registered_client.get(f"/api/videos/{video.id}").status_code == 404



def test_video_list_supports_condition_sort_and_pagination(registered_client, db_session):
    condition, _job, _snapshot = _seed_snapshot(
        db_session,
        "list-filter",
        [_item("list-low", 1, "低分作品", 10), _item("list-high", 2, "高分作品", 90)],
    )
    first = registered_client.get(f"/api/videos?condition_id={condition.id}&sort=run_score&page=1&page_size=1")
    assert first.status_code == 200
    assert first.json()["total"] == 2
    assert len(first.json()["items"]) == 1
    assert first.json()["items"][0]["run_score"] == 90
    second = registered_client.get(f"/api/videos?condition_id={condition.id}&sort=run_score&page=2&page_size=1")
    assert second.status_code == 200
    assert second.json()["items"][0]["run_score"] == 10

def test_export_csv_and_json(registered_client, db_session):
    condition, _job, _snapshot = _seed_snapshot(db_session, "export", [_item("export-a", 1, "导出作品"), _item("export-b", 2, "其他作品")])
    csv_response = registered_client.get("/api/videos/export?format=csv&search=导出")
    assert csv_response.status_code == 200
    assert csv_response.headers["content-type"].startswith("text/csv")
    assert csv_response.content.startswith(b"\xef\xbb\xbf")
    assert "导出作品".encode("utf-8") in csv_response.content
    assert "其他作品".encode("utf-8") not in csv_response.content

    json_response = registered_client.get("/api/videos/export?format=json&search=导出")
    assert json_response.status_code == 200
    assert json_response.headers["content-type"].startswith("application/json")
    assert len(json_response.json()) == 1
    assert json_response.json()[0]["title"] == "导出作品"

    condition_export = registered_client.get(f"/api/videos/export?format=json&condition_id={condition.id}")
    assert condition_export.status_code == 200
    assert len(condition_export.json()) == 2

    selected_id = json_response.json()[0]["id"]
    selected_export = registered_client.get(f"/api/videos/export?format=json&ids={selected_id}")
    assert selected_export.status_code == 200
    assert [item["id"] for item in selected_export.json()] == [selected_id]



def test_video_list_and_export_support_has_video_filter(registered_client, db_session):
    _condition, _job, _snapshot = _seed_snapshot(db_session, "has-video", [_item("video-missing", 1, "缺视频作品"), _item("video-present", 2, "有视频作品")])
    present = db_session.scalar(select(Video).where(Video.platform_video_id == "video-present"))
    video_dir = settings.media_dir / str(present.id)
    video_dir.mkdir(parents=True, exist_ok=True)
    content = b"fake-mp4-content"
    (video_dir / "video_ok.mp4").write_bytes(content)
    db_session.add(VideoFile(video_id=present.id, kind="video", local_path=f"media/{present.id}/video_ok.mp4", status="downloaded", is_current=True, mime_type="video/mp4", size_bytes=len(content), sha256=sha256_bytes(content)))
    db_session.commit()

    with_video = registered_client.get("/api/videos?has_video=true")
    without_video = registered_client.get("/api/videos?has_video=false")
    assert with_video.status_code == 200 and with_video.json()["total"] == 1
    assert with_video.json()["items"][0]["platform_video_id"] == "video-present"
    assert without_video.status_code == 200 and without_video.json()["total"] == 1
    assert without_video.json()["items"][0]["platform_video_id"] == "video-missing"

    export = registered_client.get("/api/videos/export?format=json&has_video=true")
    assert export.status_code == 200
    assert [item["platform_video_id"] for item in export.json()] == ["video-present"]

def test_export_requires_authentication(client):
    assert client.get("/api/videos/export").status_code == 401


def test_media_requires_auth_and_serves_local_file(registered_client, db_session):
    video = Video(platform="douyin", platform_video_id="media-a", title="媒体作品")
    db_session.add(video)
    db_session.flush()
    video_dir = settings.media_dir / str(video.id)
    video_dir.mkdir(parents=True, exist_ok=True)
    content = b"0123456789"
    local = video_dir / "video_test.mp4"
    local.write_bytes(content)
    db_session.add(
        VideoFile(
            video_id=video.id,
            kind="video",
            remote_url="https://cdn.example/media-a.mp4",
            local_path=f"media/{video.id}/video_test.mp4",
            mime_type="video/mp4",
            size_bytes=len(content),
            sha256=sha256_bytes(content),
            status="downloaded",
            is_current=True,
        )
    )
    db_session.commit()

    saved_headers = dict(registered_client.headers)
    registered_client.cookies.clear()
    registered_client.headers.pop("Authorization", None)
    unauthenticated = registered_client.get(f"/api/media/{video.id}/video")
    assert unauthenticated.status_code == 401
    registered_client.headers.update(saved_headers)

    response = registered_client.get(f"/api/media/{video.id}/video", headers={"Range": "bytes=0-3"})
    assert response.status_code == 206
    assert response.content == content[:4]
    assert response.headers.get("content-range", "").startswith("bytes 0-3/")

    assert registered_client.get("/api/media/999999/video").status_code == 404

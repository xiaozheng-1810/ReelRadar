from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

import app.api_core as api_core
import app.services.scheduler as scheduler_module
from app.config import settings
from app.models import Condition, CrawlJob, ScheduledTask, User, Video
from app.services.library import persist_crawl_result
from app.utils import sha256_bytes, utcnow


def _register(client, username: str, password: str = "Smoke12345!"):
    response = client.post(
        "/api/auth/register",
        json={"username": username, "password": password, "display_name": username},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _seed_snapshot(db, label: str, video_ids: list[str]):
    condition = Condition(
        name=f"冒烟条件-{label}",
        filters={"category": "食品饮料"},
        fingerprint=f"smoke-fingerprint-{label}",
        owner_id=None,
    )
    db.add(condition)
    db.flush()
    job = CrawlJob(condition_id=condition.id, trigger="manual", status="success", stage="完成")
    db.add(job)
    db.flush()
    items = []
    for rank, video_id in enumerate(video_ids, start=1):
        items.append(
            {
                "rank": rank,
                "platform": "douyin",
                "platform_video_id": video_id,
                "title": f"冒烟作品-{video_id}",
                "author_name": f"作者-{video_id}",
                "author_avatar_url": "",
                "followers_text": "粉丝数 100",
                "followers_value": 100,
                "run_score": 50 + rank,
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
                "raw": {},
                "media_capture": {},
                "_video_file": {"ok": False, "error": "冒烟测试未下载视频"},
                "_cover_file": {"ok": False, "error": "冒烟测试未下载封面"},
            }
        )
    snapshot = persist_crawl_result(
        db,
        condition.id,
        job,
        {
            "filters_applied": {"category": "食品饮料"},
            "total_results": len(items),
            "items": items,
            "captured_at": "2026-12-25T00:00:00Z",
            "incoming_dir": "",
            "search_response_count": 1,
        },
    )
    db.commit()
    return condition, job, snapshot


def test_smoke_auth_and_shared_library_boundary(client):
    """注册→登录→另一用户读取共享库→退出后会话失效的完整认证冒烟。"""
    first = _register(client, "smoke_user_a")
    assert first["created"] is True
    assert first["user"]["username"] == "smoke_user_a"

    assert client.get("/api/auth/me", headers=_auth(first["token"])).status_code == 200
    wrong_password = client.post(
        "/api/auth/login",
        json={"username": "smoke_user_a", "password": "wrong-password"},
    )
    assert wrong_password.status_code == 401
    login = client.post(
        "/api/auth/login",
        json={"username": "SMOKE_USER_A", "password": "Smoke12345!"},
    )
    assert login.status_code == 200
    login_token = login.json()["token"]

    created = client.post(
        "/api/conditions",
        headers=_auth(login_token),
        json={"name": "共享条件-冒烟", "filters": {"category": "食品饮料"}},
    )
    assert created.status_code == 200
    condition_id = created.json()["condition"]["id"]

    second = _register(client, "smoke_user_b")
    shared = client.get("/api/conditions", headers=_auth(second["token"]))
    assert shared.status_code == 200
    assert any(item["id"] == condition_id for item in shared.json()["items"])

    logout = client.post("/api/auth/logout", headers=_auth(login_token))
    assert logout.status_code == 200
    assert client.get("/api/auth/me", headers=_auth(login_token)).status_code == 401


def test_smoke_condition_crud_and_error_contract(registered_client):
    """条件的创建、列表、详情、改名、删除以及 404/409/422 契约。"""
    created = registered_client.post(
        "/api/conditions",
        json={"name": "冒烟条件-CRUD", "filters": {"category": "食品饮料"}},
    )
    assert created.status_code == 200
    condition = created.json()["condition"]
    cid = condition["id"]
    assert condition["name"] == "冒烟条件-CRUD"
    assert len(condition["fingerprint"]) == 64

    listed = registered_client.get("/api/conditions")
    assert listed.status_code == 200
    assert any(item["id"] == cid for item in listed.json()["items"])

    detail = registered_client.get(f"/api/conditions/{cid}")
    assert detail.status_code == 200
    assert detail.json()["condition"]["id"] == cid

    conflict = registered_client.post(
        "/api/conditions",
        json={"name": "冒烟条件-重复", "filters": {"category": "食品饮料"}},
    )
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["existing_id"] == cid

    invalid = registered_client.post(
        "/api/conditions",
        json={"name": "", "filters": {"category": "食品饮料"}},
    )
    assert invalid.status_code == 422

    renamed = registered_client.put(
        f"/api/conditions/{cid}",
        json={"name": "冒烟条件-CRUD-改名", "filters": {"category": "食品饮料"}},
    )
    assert renamed.status_code == 200
    assert renamed.json()["condition"]["name"] == "冒烟条件-CRUD-改名"

    missing_detail = registered_client.get("/api/conditions/999999")
    assert missing_detail.status_code == 404
    assert "不存在" in missing_detail.json()["detail"]

    deleted = registered_client.delete(f"/api/conditions/{cid}")
    assert deleted.status_code == 200
    assert deleted.json()["ok"] is True
    assert registered_client.get(f"/api/conditions/{cid}").status_code == 404
    assert registered_client.delete(f"/api/conditions/{cid}").status_code == 404


def test_smoke_job_and_schedule_endpoints(registered_client, db_session, monkeypatch):
    """任务入队→列表→详情→取消→重试→定时 CRUD 的接口冒烟，不触发真实抓取。"""
    monkeypatch.setattr("app.api_manage.crawl_manager.submit", lambda _job_id: None)
    created = registered_client.post(
        "/api/conditions",
        json={"name": "冒烟条件-任务", "filters": {"category": "美妆护肤"}},
    )
    assert created.status_code == 200
    condition_id = created.json()["condition"]["id"]

    started = registered_client.post(f"/api/conditions/{condition_id}/crawl")
    assert started.status_code == 200, started.text
    job_id = started.json()["job"]["id"]

    listed = registered_client.get("/api/jobs")
    assert listed.status_code == 200
    assert any(item["id"] == job_id for item in listed.json()["items"])

    detail = registered_client.get(f"/api/jobs/{job_id}")
    assert detail.status_code == 200
    assert detail.json()["job"]["id"] == job_id

    assert registered_client.get("/api/jobs/999999").status_code == 404
    assert registered_client.post("/api/jobs/999999/cancel").status_code == 404
    assert registered_client.post("/api/jobs/999999/retry").status_code == 404

    cancelled = registered_client.post(f"/api/jobs/{job_id}/cancel")
    assert cancelled.status_code == 200
    assert registered_client.post(f"/api/jobs/{job_id}/cancel").status_code == 409

    retried = registered_client.post(f"/api/jobs/{job_id}/retry")
    assert retried.status_code == 200
    assert retried.json()["job"]["id"] != job_id

    created_schedule = registered_client.post(
        "/api/schedules",
        json={"name": "冒烟定时", "condition_id": condition_id, "enabled": False, "interval_minutes": 30},
    )
    assert created_schedule.status_code == 200, created_schedule.text
    schedule_id = created_schedule.json()["schedule"]["id"]

    updated = registered_client.put(
        f"/api/schedules/{schedule_id}",
        json={"interval_minutes": 60, "enabled": True},
    )
    assert updated.status_code == 200
    assert updated.json()["schedule"]["interval_minutes"] == 60

    assert registered_client.put(f"/api/schedules/{schedule_id}", json={"interval_minutes": 14}).status_code == 422
    assert registered_client.post(
        "/api/schedules",
        json={"name": "过短", "condition_id": condition_id, "enabled": True, "interval_minutes": 14},
    ).status_code == 422

    listed_schedules = registered_client.get("/api/schedules")
    assert listed_schedules.status_code == 200
    assert any(item["id"] == schedule_id for item in listed_schedules.json()["items"])
    assert registered_client.put("/api/schedules/999999", json={"enabled": False}).status_code == 404
    assert registered_client.delete("/api/schedules/999999").status_code == 404
    assert registered_client.post("/api/schedules/999999/run").status_code == 404

    monkeypatch.setattr(scheduler_module.crawl_manager, "submit", lambda _job_id: None)
    # 同一条件有排队任务时不重复入队，立即执行会返回当前活动任务。
    blocked_run_now = registered_client.post(f"/api/schedules/{schedule_id}/run")
    assert blocked_run_now.status_code == 200
    assert blocked_run_now.json()["job"]["trigger"] == "manual"

    # 换一个没有活动任务的条件，立即执行创建的是 schedule 触发任务。
    other = registered_client.post(
        "/api/conditions",
        json={"name": "冒烟条件-定时立即执行", "filters": {"category": "母婴亲子"}},
    )
    assert other.status_code == 200
    other_schedule = registered_client.post(
        "/api/schedules",
        json={"name": "冒烟定时-立即执行", "condition_id": other.json()["condition"]["id"], "enabled": False, "interval_minutes": 30},
    )
    assert other_schedule.status_code == 200
    other_schedule_id = other_schedule.json()["schedule"]["id"]
    run_now = registered_client.post(f"/api/schedules/{other_schedule_id}/run")
    assert run_now.status_code == 200
    assert run_now.json()["job"]["trigger"] == "schedule"

    assert registered_client.delete(f"/api/schedules/{schedule_id}").status_code == 200
    assert registered_client.delete(f"/api/schedules/{other_schedule_id}").status_code == 200
    assert registered_client.delete(f"/api/conditions/{condition_id}").status_code == 200
    assert registered_client.delete(f"/api/conditions/{other.json()['condition']['id']}").status_code == 200
    db_session.expire_all()
    assert db_session.scalar(select(ScheduledTask).where(ScheduledTask.id == schedule_id)) is None


def test_smoke_ranking_library_trash_export_and_media(registered_client, db_session):
    """榜单、作品列表/详情、单条与批量软删除、恢复、彻底删除、导出和媒体的接口冒烟。"""
    condition, _job, snapshot = _seed_snapshot(db_session, "library", ["smoke-video-a", "smoke-video-b"])
    video_a = db_session.scalar(select(Video).where(Video.platform_video_id == "smoke-video-a"))
    video_b = db_session.scalar(select(Video).where(Video.platform_video_id == "smoke-video-b"))

    ranking = registered_client.get(f"/api/ranking?condition_id={condition.id}")
    assert ranking.status_code == 200
    payload = ranking.json()
    assert payload["condition"]["id"] == condition.id
    assert payload["snapshot"]["id"] == snapshot.id
    assert len(payload["snapshot"]["ranked"]) == 2
    assert len(payload["history"]) == 1

    empty_ranking = registered_client.get("/api/ranking?condition_id=999999")
    assert empty_ranking.status_code == 200
    assert empty_ranking.json()["snapshot"] is None

    listed = registered_client.get("/api/videos?sort=run_score")
    assert listed.status_code == 200
    assert listed.json()["total"] == 2

    detail = registered_client.get(f"/api/videos/{video_a.id}")
    assert detail.status_code == 200
    assert detail.json()["video"]["platform_video_id"] == "smoke-video-a"

    assert registered_client.get("/api/videos/999999").status_code == 404
    assert registered_client.request("DELETE", "/api/videos/999999", json={"reason": "不存在"}).status_code == 404

    soft_deleted = registered_client.request(
        "DELETE", f"/api/videos/{video_a.id}", json={"reason": "冒烟测试移入回收站"}
    )
    assert soft_deleted.status_code == 200
    assert registered_client.get("/api/videos").json()["total"] == 1
    assert registered_client.get("/api/videos?deleted=true").json()["total"] == 1

    bulk_deleted = registered_client.post(
        "/api/videos/bulk-delete?reason=冒烟批量删除", json={"ids": [video_b.id]}
    )
    assert bulk_deleted.status_code == 200
    assert bulk_deleted.json()["changed"] == 1
    assert registered_client.get("/api/videos").json()["total"] == 0

    restored = registered_client.post("/api/videos/restore", json={"ids": [video_a.id, video_b.id]})
    assert restored.status_code == 200
    assert restored.json()["changed"] == 2
    assert registered_client.get("/api/videos").json()["total"] == 2

    blocked_purge = registered_client.post("/api/videos/purge", json={"ids": [video_a.id]})
    assert blocked_purge.status_code == 409
    assert "回收站" in blocked_purge.json()["detail"]

    assert registered_client.request("DELETE", f"/api/videos/{video_a.id}", json={"reason": "再次删除"}).status_code == 200
    purged = registered_client.post("/api/videos/purge", json={"ids": [video_a.id]})
    assert purged.status_code == 200
    assert purged.json()["purged"] == 1
    assert registered_client.get(f"/api/videos/{video_a.id}").status_code == 404

    csv_export = registered_client.get("/api/videos/export?format=csv")
    assert csv_export.status_code == 200
    assert csv_export.content.startswith(b"\xef\xbb\xbf")
    json_export = registered_client.get("/api/videos/export?format=json")
    assert json_export.status_code == 200
    assert len(json_export.json()) == 1

    # 媒体：不存在的作品与不支持的 kind 均返回 404。
    assert registered_client.get("/api/media/999999/video").status_code == 404
    assert registered_client.get(f"/api/media/{video_b.id}/subtitle").status_code == 404
    assert registered_client.get(f"/api/media/{video_b.id}/video").status_code == 404


def test_smoke_dashboard_settings_schema_target_and_audit(registered_client, monkeypatch):
    """工作台、设置读取/保存、结构读取、目标站状态和审计日志的冒烟。"""
    dashboard = registered_client.get("/api/dashboard")
    assert dashboard.status_code == 200
    assert {"stats", "target_session", "runtime_options", "recent_jobs", "conditions"} <= dashboard.json().keys()

    settings_before = registered_client.get("/api/settings")
    assert settings_before.status_code == 200
    assert settings_before.json()["target_url"]
    assert settings_before.json()["scheduler_min_interval_minutes"] == 15

    saved = registered_client.put(
        "/api/settings",
        json={
            "min_delay_seconds": 7,
            "max_delay_seconds": 14,
            "download_video": True,
            "download_cover": False,
            "top_n": 10,
        },
    )
    assert saved.status_code == 200
    assert saved.json()["runtime"]["min_delay_seconds"] == 7
    assert saved.json()["runtime"]["download_cover"] is False

    invalid_settings = registered_client.put(
        "/api/settings",
        json={
            "min_delay_seconds": 5,
            "max_delay_seconds": 4,
            "download_video": True,
            "download_cover": True,
            "top_n": 10,
        },
    )
    assert invalid_settings.status_code == 422

    schema = registered_client.get("/api/schema")
    assert schema.status_code == 200
    assert schema.json()["schema"]["category"]["label"] == "品类筛选"

    target_status = registered_client.get("/api/target/status")
    assert target_status.status_code == 200
    assert "login_window_running" in target_status.json()

    monkeypatch.setattr(api_core, "login_running", lambda: False)
    audits = registered_client.get("/api/audit-logs")
    assert audits.status_code == 200
    actions = {item["action"] for item in audits.json()["items"]}
    assert {"register", "update_settings"} <= actions

    unknown = registered_client.get("/api/not-exist")
    assert unknown.status_code == 404

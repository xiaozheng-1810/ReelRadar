from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Video
from app.utils import utcnow

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEST_DATA_DIR = Path(os.environ["CMM_DATA_DIR"])


def test_health_uses_isolated_data_dir(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert Path(payload["data_dir"]).resolve() == TEST_DATA_DIR.resolve()
    assert Path(payload["data_dir"]).resolve() != (PROJECT_ROOT / "data").resolve()
    assert os.environ["CMM_DATA_DIR"] == str(TEST_DATA_DIR)


def test_authentication_and_protected_routes(client):
    assert client.get("/api/conditions").status_code == 401
    response = client.post(
        "/api/auth/register",
        json={"username": "auth_user", "password": "Auth12345!", "display_name": "认证用户"},
    )
    assert response.status_code == 200
    token = response.json()["token"]
    assert token
    assert client.post(
        "/api/auth/register",
        json={"username": "auth_user", "password": "Auth12345!"},
    ).status_code == 409
    assert client.post(
        "/api/auth/login",
        json={"username": "auth_user", "password": "wrong-password"},
    ).status_code == 401
    login = client.post(
        "/api/auth/login",
        json={"username": "auth_user", "password": "Auth12345!"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['token']}"}
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["username"] == "auth_user"


def test_condition_fingerprint_conflict_and_delete(registered_client):
    filters = {
        "category": "食品饮料",
        "hot_tags": ["新发素材", "品牌自营号"],
        "date_range": "近7天",
        "sort": {"field": "跑量分"},
    }
    created = registered_client.post("/api/conditions", json={"name": "食品饮料近7天", "filters": filters})
    assert created.status_code == 200, created.text
    condition = created.json()["condition"]
    assert len(condition["fingerprint"]) == 64
    assert condition["filters"]["hot_tags"] == ["品牌自营号", "新发素材"]

    duplicate_filters = {
        "sort": {"field": " 跑量分 "},
        "date_range": "近7天",
        "hot_tags": ["品牌自营号", " 新发素材 "],
        "category": " 食品饮料 ",
    }
    conflict = registered_client.post("/api/conditions", json={"name": "重复条件", "filters": duplicate_filters})
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["existing_id"] == condition["id"]

    listed = registered_client.get("/api/conditions")
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1
    deleted = registered_client.delete(f"/api/conditions/{condition['id']}")
    assert deleted.status_code == 200
    assert registered_client.get("/api/conditions").json()["items"] == []


def test_default_schema_marks_unsupported_filters(registered_client):
    response = registered_client.get("/api/schema")
    assert response.status_code == 200
    schema = response.json()["schema"]
    unsupported = {item["label"] for item in schema["unsupported"]}
    assert {"受众画像", "广告属性", "素材属性", "发现城市", "直播筛选"} <= unsupported
    assert schema["category"]["label"] == "品类筛选"
    assert "popover_filters" in schema


def test_purge_is_only_allowed_from_recycle_bin(registered_client, db_session):
    video = Video(platform="douyin", platform_video_id="preflight-video-1", title="预检测试视频", author_name="测试账号")
    db_session.add(video)
    db_session.commit()
    video_id = video.id

    blocked = registered_client.post("/api/videos/purge", json={"ids": [video_id]})
    assert blocked.status_code == 409
    assert "回收站" in blocked.json()["detail"]

    soft_deleted = registered_client.post(
        f"/api/videos/bulk-delete?reason=预检回收站", json={"ids": [video_id]}
    )
    assert soft_deleted.status_code == 200
    assert soft_deleted.json()["changed"] == 1
    db_session.expire_all()
    assert db_session.get(Video, video_id).deleted_at is not None

    restored = registered_client.post("/api/videos/restore", json={"ids": [video_id]})
    assert restored.status_code == 200
    assert restored.json()["changed"] == 1
    db_session.expire_all()
    assert db_session.get(Video, video_id).deleted_at is None

    assert registered_client.post(
        f"/api/videos/bulk-delete?reason=再次移入回收站", json={"ids": [video_id]}
    ).status_code == 200
    purged = registered_client.post("/api/videos/purge", json={"ids": [video_id]})
    assert purged.status_code == 200
    db_session.expire_all()
    assert db_session.scalar(select(Video).where(Video.id == video_id)) is None

    audit_actions = {item["action"] for item in registered_client.get("/api/audit-logs").json()["items"]}
    assert {"bulk_soft_delete_video", "restore_video", "purge_video"} <= audit_actions

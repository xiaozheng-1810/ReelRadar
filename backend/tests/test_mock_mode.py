from __future__ import annotations

import time
from pathlib import Path

import pytest
from sqlalchemy import select

from app.config import settings
from app.models import CrawlSnapshot, Video, VideoFile
from app.services.crawler import CrawlError, RuntimeOptions, TargetCrawler


def _write_mock_assets(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "mock_video.mp4").write_bytes(b"mock-mp4-bytes")
    (directory / "mock_cover.png").write_bytes(b"mock-cover-bytes")


def _wait_job(client, job_id: int, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        response = client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200, response.text
        last = response.json()["job"]
        if last["status"] in {"success", "failed", "cancelled"}:
            return last
        time.sleep(0.05)
    raise AssertionError(f"job did not finish, last={last and last.get('status')}")


def test_mock_mode_status_and_network_guards(registered_client, monkeypatch):
    monkeypatch.setenv("CMM_MOCK_CRAWL", "1")
    target = registered_client.get("/api/target/status")
    assert target.status_code == 200
    payload = target.json()
    assert payload["status"] == "mock"
    assert payload["has_state"] is False
    assert payload["login_window_running"] is False

    assert registered_client.post("/api/target/login").status_code == 409
    assert registered_client.delete("/api/target/session").status_code == 409
    assert registered_client.post("/api/schema/probe").status_code == 409

    settings_payload = registered_client.get("/api/settings").json()
    assert settings_payload["target_session"]["status"] == "mock"
    assert settings_payload["credentials_configured"] is False
    assert registered_client.get("/api/health").json()["mock_crawl"] is True


def test_mock_crawl_never_launches_browser_and_archives_files(registered_client, db_session, monkeypatch, tmp_path):
    monkeypatch.setenv("CMM_MOCK_CRAWL", "1")
    _write_mock_assets(tmp_path)
    monkeypatch.setenv("CMM_MOCK_MEDIA_DIR", str(tmp_path))

    def fail_launch(*_args, **_kwargs):
        raise AssertionError("Mock mode must not launch a browser")

    monkeypatch.setattr(TargetCrawler, "_launch", fail_launch)

    created = registered_client.post(
        "/api/conditions",
        json={"name": "本地 Mock 条件", "filters": {"category": "食品饮料"}},
    )
    assert created.status_code == 200, created.text
    condition_id = created.json()["condition"]["id"]
    started = registered_client.post(f"/api/conditions/{condition_id}/crawl")
    assert started.status_code == 200, started.text
    job = _wait_job(registered_client, started.json()["job"]["id"])
    assert job["status"] == "success", job
    assert job["total_items"] == 3
    assert job["downloaded_items"] == 3

    snapshot = db_session.scalar(select(CrawlSnapshot).where(CrawlSnapshot.job_id == job["id"]))
    assert snapshot is not None
    assert snapshot.summary["top_n"] == 3
    assert snapshot.summary["video_downloaded"] == 3
    assert snapshot.summary["cover_downloaded"] == 3
    assert snapshot.summary["search_response_count"] == 0
    videos = list(db_session.scalars(select(Video)).all())
    assert len(videos) == 3
    assert all(video.platform_video_id.startswith("mock-local-") for video in videos)
    files = list(db_session.scalars(select(VideoFile)).all())
    assert len(files) == 6
    assert all(item.status == "downloaded" for item in files)
    for item in files:
        assert item.local_path.startswith("media/")
        assert (settings.data_dir / item.local_path).is_file()
    # The mock never writes a target-session file into the isolated data dir.
    assert not settings.target_state_path.exists()


def test_mock_crawl_requires_local_assets(registered_client, db_session, monkeypatch, tmp_path):
    monkeypatch.setenv("CMM_MOCK_CRAWL", "1")
    monkeypatch.setenv("CMM_MOCK_MEDIA_DIR", str(tmp_path / "missing"))

    created = registered_client.post(
        "/api/conditions",
        json={"name": "本地 Mock 缺素材", "filters": {"category": "美妆护肤"}},
    )
    assert created.status_code == 200, created.text
    condition_id = created.json()["condition"]["id"]
    started = registered_client.post(f"/api/conditions/{condition_id}/crawl")
    assert started.status_code == 200, started.text
    job = _wait_job(registered_client, started.json()["job"]["id"])
    assert job["status"] == "failed"
    assert job["error_code"] == "CRAWL_FAILED"
    assert "Mock 素材不存在" in job["error_message"]
    assert job["snapshot_id"] is None
    assert db_session.scalar(select(CrawlSnapshot).where(CrawlSnapshot.job_id == job["id"])) is None


def test_mock_crawler_direct_call_uses_options(monkeypatch, tmp_path):
    monkeypatch.setenv("CMM_MOCK_CRAWL", "1")
    _write_mock_assets(tmp_path)
    monkeypatch.setenv("CMM_MOCK_MEDIA_DIR", str(tmp_path))
    crawler = TargetCrawler(RuntimeOptions(top_n=2, download_video=False, download_cover=True), job_id=9001)
    try:
        result = crawler.crawl({"category": "食品饮料"})
        assert len(result["items"]) == 2
        assert result["items"][0]["_video_file"]["ok"] is False
        assert result["items"][0]["_cover_file"]["ok"] is True
        assert result["search_response_count"] == 0
    finally:
        crawler.cleanup_incoming()


def test_mock_crawler_errors_without_assets(monkeypatch, tmp_path):
    monkeypatch.setenv("CMM_MOCK_CRAWL", "1")
    monkeypatch.setenv("CMM_MOCK_MEDIA_DIR", str(tmp_path / "nope"))
    crawler = TargetCrawler(RuntimeOptions(top_n=1), job_id=9002)
    try:
        with pytest.raises(CrawlError, match="Mock 素材不存在"):
            crawler.crawl({"category": "食品饮料"})
    finally:
        crawler.cleanup_incoming()

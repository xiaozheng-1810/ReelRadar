from __future__ import annotations

import time

from sqlalchemy import func, select

import app.services.jobs as jobs_module
from app.models import CrawlJob, CrawlLog, CrawlSnapshot, ErrorLog, Video
from app.services.crawler import CrawlCancelled, PageStructureChanged, RiskControl


def _fake_crawl_result(job_id: int) -> dict:
    return {
        "filters_applied": {"category": "食品饮料"},
        "total_results": 1,
        "items": [
            {
                "rank": 1,
                "platform": "douyin",
                "platform_video_id": f"mock-crawl-video-{job_id}",
                "title": f"Mock 抓取作品-{job_id}",
                "author_name": "Mock 测试账号",
                "author_url": "https://example.test/author",
                "author_avatar_url": "",
                "followers_text": "粉丝数 100",
                "followers_value": 100,
                "run_score": 50,
                "delivery_days": 3,
                "delivery_period": "12/22-12/24",
                "like_count": 10,
                "comment_count": 2,
                "share_count": 1,
                "like_text": "10",
                "comment_text": "2",
                "share_text": "1",
                "cover_url": "https://example.test/cover.webp",
                "source_url": f"https://www.douyin.com/video/mock-crawl-video-{job_id}",
                "publish_date": "",
                "duration_seconds": 0,
                "raw": {},
                "media_capture": {},
                "_video_file": {"ok": False, "error": "Mock 未下载视频"},
                "_cover_file": {"ok": False, "error": "Mock 未下载封面"},
            }
        ],
        "captured_at": "2026-12-25T00:00:00Z",
        "incoming_dir": "",
        "search_response_count": 1,
    }


def _fake_crawler(behavior: str, *, calls: list | None = None, instances: list | None = None):
    """behavior: success / risk / structure / cancel"""

    class MockCrawler:
        def __init__(self, options, job_id):
            self.options = options
            self.job_id = job_id
            self.logger = None
            self.cleanup_called = False
            if instances is not None:
                instances.append(self)

        def cleanup_incoming(self):
            self.cleanup_called = True

        def crawl(self, filters, cancel_event=None, progress_callback=None):
            if calls is not None:
                calls.append(self.job_id)
            if self.logger:
                self.logger("info", "Mock 抓取已启动", {"job_id": self.job_id})
            if progress_callback:
                progress_callback(30, "Mock 读取卡片")
            if behavior == "risk":
                raise RiskControl("目标站点返回 HTTP 429（访问频繁），任务已停止，未自动重试")
            if behavior == "structure":
                raise PageStructureChanged("页面结构已改版，未找到核心筛选区域，请刷新结构感知后重试")
            if behavior == "cancel":
                if progress_callback:
                    progress_callback(50, "Mock 逐条读取卡片")
                while not (cancel_event and cancel_event.is_set()):
                    time.sleep(0.01)
                raise CrawlCancelled()
            if progress_callback:
                progress_callback(80, "Mock 写入本地作品库")
            return _fake_crawl_result(self.job_id)

    return MockCrawler


def _wait_job_status(client, job_id: int, statuses: set[str], timeout: float = 8.0) -> dict:
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        response = client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200, response.text
        last = response.json()["job"]
        if last["status"] in statuses:
            return last
        time.sleep(0.02)
    raise AssertionError(f"job {job_id} did not reach {statuses}, last={last and last.get('status')}")


def _start_mock_crawl(registered_client, label: str):
    created = registered_client.post(
        "/api/conditions",
        json={"name": f"Mock 条件-{label}", "filters": {"category": "食品饮料"}},
    )
    assert created.status_code == 200, created.text
    condition_id = created.json()["condition"]["id"]
    started = registered_client.post(f"/api/conditions/{condition_id}/crawl")
    assert started.status_code == 200, started.text
    return condition_id, started.json()["job"]["id"]


def test_mock_crawl_success_creates_snapshot_and_library(registered_client, db_session, monkeypatch):
    calls: list[int] = []
    instances = []
    monkeypatch.setattr(jobs_module, "TargetCrawler", _fake_crawler("success", calls=calls, instances=instances))
    condition_id, job_id = _start_mock_crawl(registered_client, "成功")

    job = _wait_job_status(registered_client, job_id, {"success"})
    assert job["status"] == "success"
    assert job["progress"] == 100
    assert job["error_code"] is None
    assert job["risk_detected"] is False
    assert job["snapshot"] is not None
    assert job["snapshot"]["status"] == "success"
    assert calls == [job_id]
    assert len(instances) == 1 and instances[0].cleanup_called is True

    snapshot = db_session.scalar(select(CrawlSnapshot).where(CrawlSnapshot.job_id == job_id))
    assert snapshot is not None
    assert snapshot.condition_id == condition_id
    assert snapshot.total_results == 1
    assert (snapshot.summary or {}).get("top_n") == 1

    video = db_session.scalar(select(Video).where(Video.platform_video_id == f"mock-crawl-video-{job_id}"))
    assert video is not None
    assert video.deleted_at is None
    assert registered_client.get("/api/videos").json()["total"] == 1
    ranking = registered_client.get(f"/api/ranking?condition_id={condition_id}")
    assert ranking.status_code == 200
    assert ranking.json()["snapshot"]["id"] == snapshot.id

    logs = list(db_session.scalars(select(CrawlLog).where(CrawlLog.job_id == job_id)).all())
    messages = [row.message for row in logs]
    assert any("Mock 抓取已启动" in message for message in messages)
    assert any("开始执行抓取任务" in message for message in messages)
    assert any("开始写入本地作品库和榜单快照" in message for message in messages)
    assert any(row.level == "success" and "条：" in row.message for row in logs)
    assert job["stage"] == "抓取与本地更新完成"


def test_mock_crawl_risk_control_stops_without_auto_retry(registered_client, db_session, monkeypatch):
    calls: list[int] = []
    instances = []
    monkeypatch.setattr(jobs_module, "TargetCrawler", _fake_crawler("risk", calls=calls, instances=instances))
    condition_id, job_id = _start_mock_crawl(registered_client, "风控")

    job = _wait_job_status(registered_client, job_id, {"failed"})
    assert job["status"] == "failed"
    assert job["error_code"] == "RISK_CONTROL"
    assert job["risk_detected"] is True
    assert "429" in job["error_message"]
    assert "已停止" in job["error_message"]
    assert "未自动重试" in job["error_message"]
    assert job["snapshot"] is None
    assert calls == [job_id]
    assert len(instances) == 1 and instances[0].cleanup_called is True

    db_session.expire_all()
    assert db_session.scalar(select(func.count(CrawlSnapshot.id)).where(CrawlSnapshot.job_id == job_id)) == 0
    assert db_session.scalar(select(func.count(ErrorLog.id)).where(ErrorLog.job_id == job_id)) == 1
    assert db_session.scalar(select(func.count(Video.id))) == 0

    # 风险任务停止后不自动产生新任务，等待一小段时间确认没有隐性重试。
    time.sleep(0.15)
    jobs = registered_client.get("/api/jobs").json()["items"]
    assert [item["id"] for item in jobs] == [job_id]
    assert calls == [job_id]

    # 风控任务只能人工确认后手动重试；未确认返回 409。
    blocked = registered_client.post(f"/api/jobs/{job_id}/retry")
    assert blocked.status_code == 409
    assert "风控" in blocked.json()["detail"]


def test_mock_crawl_page_structure_changed_reports_chinese_guidance(registered_client, db_session, monkeypatch):
    calls: list[int] = []
    instances = []
    monkeypatch.setattr(jobs_module, "TargetCrawler", _fake_crawler("structure", calls=calls, instances=instances))
    condition_id, job_id = _start_mock_crawl(registered_client, "改版")

    job = _wait_job_status(registered_client, job_id, {"failed"})
    assert job["status"] == "failed"
    assert job["error_code"] == "PAGE_STRUCTURE_CHANGED"
    assert job["risk_detected"] is False
    assert "页面结构已改版" in job["error_message"]
    assert "结构感知" in job["error_message"]
    assert job["snapshot"] is None
    assert calls == [job_id]
    assert len(instances) == 1 and instances[0].cleanup_called is True

    db_session.expire_all()
    assert db_session.scalar(select(func.count(CrawlSnapshot.id)).where(CrawlSnapshot.job_id == job_id)) == 0
    logs = list(db_session.scalars(select(CrawlLog).where(CrawlLog.job_id == job_id)).all())
    assert any("页面结构已改版" in row.message for row in logs)


def test_mock_crawl_cancel_stops_running_job_and_marks_cancelled(registered_client, db_session, monkeypatch):
    calls: list[int] = []
    instances = []
    monkeypatch.setattr(jobs_module, "TargetCrawler", _fake_crawler("cancel", calls=calls, instances=instances))
    condition_id, job_id = _start_mock_crawl(registered_client, "取消")

    running = _wait_job_status(registered_client, job_id, {"running"})
    assert running["status"] == "running"
    assert running["progress"] <= 99

    cancelled = registered_client.post(f"/api/jobs/{job_id}/cancel")
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["ok"] is True

    job = _wait_job_status(registered_client, job_id, {"cancelled"})
    assert job["status"] == "cancelled"
    assert job["error_code"] == "CANCELLED"
    assert job["risk_detected"] is False
    assert job["cancel_requested"] is True
    assert job["snapshot"] is None
    assert calls == [job_id]
    assert len(instances) == 1 and instances[0].cleanup_called is True

    db_session.expire_all()
    assert db_session.scalar(select(func.count(CrawlSnapshot.id)).where(CrawlSnapshot.job_id == job_id)) == 0
    assert db_session.scalar(select(func.count(ErrorLog.id)).where(ErrorLog.job_id == job_id)) == 0
    assert db_session.scalar(select(func.count(Video.id))) == 0

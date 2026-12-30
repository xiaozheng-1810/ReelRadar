from __future__ import annotations

import time
from datetime import timedelta

import pytest
from sqlalchemy import func, select

import app.services.jobs as jobs_module
import app.services.scheduler as scheduler_module
from app.models import Condition, CrawlJob, CrawlLog, ErrorLog, ScheduledTask
from app.services.crawler import CrawlCancelled, CrawlError, PageStructureChanged, RiskControl, TargetLoginRequired, UnsupportedFilter
from app.services.jobs import CrawlManager
from app.services.scheduler import SchedulerService
from app.utils import utcnow


def _fake_result(job_id: int) -> dict:
    return {
        "filters_applied": {"category": "食品饮料"},
        "total_results": 1,
        "items": [
            {
                "rank": 1,
                "platform": "douyin",
                "platform_video_id": f"job-video-{job_id}",
                "title": f"任务测试视频-{job_id}",
                "author_name": "任务测试账号",
                "author_url": "https://example.test/author",
                "author_avatar_url": "",
                "followers_text": "粉丝数: 100",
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
                "source_url": f"https://www.douyin.com/video/job-video-{job_id}",
                "publish_date": "",
                "duration_seconds": 0,
                "raw": {},
                "media_capture": {},
                "_video_file": {"ok": False, "error": "Mock 未下载视频"},
                "_cover_file": {"ok": False, "error": "Mock 未下载封面"},
            }
        ],
        "captured_at": "2026-12-24T00:00:00Z",
        "incoming_dir": "",
        "search_response_count": 1,
    }


def _make_fake_crawler(*, order=None, exception=None, block=False, instances=None):
    class FakeCrawler:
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
            if order is not None:
                order.append(self.job_id)
            if progress_callback:
                progress_callback(50, "Mock 抓取中")
            if self.logger:
                self.logger("info", "Mock 任务日志", {"password": "unit-secret", "job_id": self.job_id})
            if exception is not None:
                raise exception
            if block:
                while not (cancel_event and cancel_event.is_set()):
                    time.sleep(0.01)
                raise CrawlCancelled()
            return _fake_result(self.job_id)

    return FakeCrawler


def _condition(db, label: str) -> Condition:
    condition = Condition(name=f"任务条件-{label}", filters={"category": "食品饮料"}, fingerprint=f"job-fingerprint-{label}", owner_id=None)
    db.add(condition)
    db.flush()
    return condition


def _queued_job(db, condition: Condition, label: str = "job") -> CrawlJob:
    job = CrawlJob(condition_id=condition.id, trigger="manual", status="queued", stage="等待执行", total_items=10)
    db.add(job)
    db.flush()
    return job


def _wait_for_status(db, job_id: int, statuses: set[str], timeout: float = 6.0) -> CrawlJob:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        db.expire_all()
        job = db.get(CrawlJob, job_id)
        if job and job.status in statuses:
            return job
        time.sleep(0.02)
    raise AssertionError(f"job {job_id} did not reach {statuses}")


def test_queue_is_single_worker_and_writes_redacted_logs(db_session, monkeypatch):
    manager = CrawlManager()
    order: list[int] = []
    instances = []
    monkeypatch.setattr(jobs_module, "TargetCrawler", _make_fake_crawler(order=order, instances=instances))
    jobs = []
    for index in range(3):
        condition = _condition(db_session, f"queue-{index}")
        jobs.append(_queued_job(db_session, condition))
    db_session.commit()
    for job in jobs:
        manager.submit(job.id)
    for job in jobs:
        final = _wait_for_status(db_session, job.id, {"success"})
        assert final.status == "success"
        assert final.stage == "抓取与本地更新完成"
    assert order == [job.id for job in jobs]
    assert manager.max_workers == 1

    logs = list(db_session.scalars(select(CrawlLog).where(CrawlLog.job_id == jobs[0].id)).all())
    assert any("Mock 任务日志" in log.message for log in logs)
    assert any(log.details.get("password") == "[redacted]" for log in logs)
    assert instances[0].cleanup_called is True
    manager.shutdown()
    assert not manager.is_active(jobs[0].id)


@pytest.mark.parametrize(
    "exception, expected_code, expected_risk",
    [
        (TargetLoginRequired("目标站点登录已失效"), "TARGET_LOGIN_REQUIRED", False),
        (RiskControl("目标站点返回 HTTP 429"), "RISK_CONTROL", True),
        (UnsupportedFilter("筛选项当前待适配"), "UNSUPPORTED_FILTER", False),
        (PageStructureChanged("页面结构已变化"), "PAGE_STRUCTURE_CHANGED", False),
        (CrawlError("未知抓取错误"), "CRAWL_FAILED", False),
    ],
)
def test_job_failures_keep_explicit_codes_and_chinese_messages(db_session, monkeypatch, exception, expected_code, expected_risk):
    manager = CrawlManager()
    instances = []
    monkeypatch.setattr(jobs_module, "TargetCrawler", _make_fake_crawler(exception=exception, instances=instances))
    condition = _condition(db_session, f"error-{expected_code}")
    job = _queued_job(db_session, condition)
    db_session.commit()
    manager.submit(job.id)
    final = _wait_for_status(db_session, job.id, {"failed"})
    assert final.error_code == expected_code
    assert final.risk_detected is expected_risk
    assert final.error_message
    assert db_session.scalar(select(func.count(ErrorLog.id)).where(ErrorLog.job_id == job.id)) == 1
    assert instances[0].cleanup_called is True
    manager.shutdown()


def test_running_job_can_be_cancelled_and_queued_job_can_be_cancelled(db_session, monkeypatch):
    manager = CrawlManager()
    instances = []
    monkeypatch.setattr(jobs_module, "TargetCrawler", _make_fake_crawler(block=True, instances=instances))
    condition = _condition(db_session, "cancel-running")
    job = _queued_job(db_session, condition)
    db_session.commit()
    manager.submit(job.id)
    _wait_for_status(db_session, job.id, {"running"})
    assert manager.cancel(job.id) is True
    final = _wait_for_status(db_session, job.id, {"cancelled"})
    assert final.cancel_requested is True
    assert instances[0].cleanup_called is True

    queued_condition = _condition(db_session, "cancel-queued")
    queued = _queued_job(db_session, queued_condition)
    db_session.commit()
    assert manager.cancel(queued.id) is True
    db_session.expire_all()
    assert db_session.get(CrawlJob, queued.id).status == "cancelled"
    assert any(log.message == "任务在排队阶段被用户取消" for log in db_session.scalars(select(CrawlLog).where(CrawlLog.job_id == queued.id)).all())
    manager.shutdown()
    assert not manager.is_active(job.id)


def test_risk_control_pauses_enabled_schedules_for_same_condition(db_session, monkeypatch):
    """风控停止后禁止自动重试：同条件下已启用的定时任务必须暂停，不能下一周期再次入队。"""
    manager = CrawlManager()
    monkeypatch.setattr(
        jobs_module,
        "TargetCrawler",
        _make_fake_crawler(exception=RiskControl("目标站点返回 HTTP 429（访问频繁），任务已停止，未自动重试")),
    )
    condition = _condition(db_session, "risk-pause-schedule")
    other_condition = _condition(db_session, "risk-other-condition")
    now = utcnow()
    schedule = ScheduledTask(name="风控前定时", condition_id=condition.id, enabled=True, interval_minutes=30, next_run_at=now - timedelta(minutes=1))
    other_schedule = ScheduledTask(name="其他条件定时", condition_id=other_condition.id, enabled=True, interval_minutes=30, next_run_at=now + timedelta(hours=1))
    job = _queued_job(db_session, condition)
    db_session.add_all([schedule, other_schedule])
    db_session.commit()

    manager.submit(job.id)
    final = _wait_for_status(db_session, job.id, {"failed"})
    assert final.error_code == "RISK_CONTROL"
    assert final.risk_detected is True

    db_session.expire_all()
    paused = db_session.get(ScheduledTask, schedule.id)
    untouched = db_session.get(ScheduledTask, other_schedule.id)
    assert paused.enabled is False
    assert untouched.enabled is True
    assert paused.next_run_at is None

    submitted: list[int] = []
    monkeypatch.setattr(scheduler_module.crawl_manager, "submit", lambda job_id: submitted.append(job_id))
    SchedulerService().tick(now=utcnow())
    assert submitted == []
    manager.shutdown()


def test_scheduler_enqueues_due_tasks_and_respects_busy_disabled_and_future(db_session, monkeypatch):
    submitted: list[int] = []
    monkeypatch.setattr(scheduler_module.crawl_manager, "submit", lambda job_id: submitted.append(job_id))
    now = utcnow()
    service = SchedulerService()

    due_condition = _condition(db_session, "sched-due")
    due_task = ScheduledTask(name="到期任务", condition_id=due_condition.id, enabled=True, interval_minutes=30, next_run_at=now - timedelta(minutes=1))
    db_session.add(due_task)
    db_session.commit()
    service.tick(now=now)
    db_session.expire_all()
    due_jobs = list(db_session.scalars(select(CrawlJob).where(CrawlJob.condition_id == due_condition.id)).all())
    assert len(due_jobs) == 1
    assert due_jobs[0].trigger == "schedule"
    assert due_jobs[0].created_at == now
    assert submitted == [due_jobs[0].id]
    due_task = db_session.get(ScheduledTask, due_task.id)
    assert due_task.last_run_at == now
    assert due_task.next_run_at == now + timedelta(minutes=30)
    assert due_task.last_job_id == due_jobs[0].id

    active = CrawlJob(condition_id=due_condition.id, trigger="manual", status="running", stage="占用中")
    db_session.add(active)
    db_session.commit()
    due_task.next_run_at = now - timedelta(minutes=1)
    db_session.commit()
    returned = service.enqueue_task(db_session, due_task, now=now)
    assert returned is not None and returned.id == active.id
    db_session.expire_all()
    due_task = db_session.get(ScheduledTask, due_task.id)
    assert due_task.next_run_at == now + timedelta(minutes=5)
    assert db_session.scalar(select(func.count(CrawlJob.id)).where(CrawlJob.condition_id == due_condition.id)) == 2

    disabled_condition = _condition(db_session, "sched-disabled")
    db_session.add(ScheduledTask(name="禁用任务", condition_id=disabled_condition.id, enabled=False, interval_minutes=30, next_run_at=now - timedelta(minutes=1)))
    future_condition = _condition(db_session, "sched-future")
    db_session.add(ScheduledTask(name="未来任务", condition_id=future_condition.id, enabled=True, interval_minutes=30, next_run_at=now + timedelta(hours=1)))
    db_session.commit()
    service.tick(now=now)
    assert db_session.scalar(select(func.count(CrawlJob.id)).where(CrawlJob.condition_id == disabled_condition.id)) == 0
    assert db_session.scalar(select(func.count(CrawlJob.id)).where(CrawlJob.condition_id == future_condition.id)) == 0

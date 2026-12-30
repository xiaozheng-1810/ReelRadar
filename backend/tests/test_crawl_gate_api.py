from __future__ import annotations

from datetime import timedelta
from dataclasses import replace

from sqlalchemy import select

import app.services.scheduler as scheduler_module
from app.config import settings
from app.models import Condition, CrawlJob, ScheduledTask
from app.utils import utcnow


def _condition(db, label: str) -> Condition:
    condition = Condition(name=f"闸门API条件-{label}", filters={"category": "食品饮料"}, fingerprint=f"gate-api-fingerprint-{label}", owner_id=None)
    db.add(condition)
    db.commit()
    return condition


def _enable_gate(monkeypatch, *, cooldown=120, min_interval=60, daily=2):
    monkeypatch.setattr(
        "app.services.crawl_gate.settings",
        replace(settings, real_crawl_cooldown_minutes=cooldown, real_crawl_min_interval_minutes=min_interval, real_crawl_daily_limit=daily),
    )
    monkeypatch.delenv("CMM_MOCK_CRAWL", raising=False)


def test_manual_crawl_returns_429_during_risk_cooldown_and_creates_no_job(registered_client, db_session, monkeypatch):
    _enable_gate(monkeypatch, cooldown=120, min_interval=0, daily=0)
    monkeypatch.setattr("app.api_manage.crawl_manager.submit", lambda _job_id: None)
    condition = _condition(db_session, "api-cooldown")
    now = utcnow()
    db_session.add(
        CrawlJob(
            condition_id=condition.id, trigger="manual", status="failed", stage="已停止",
            risk_detected=True, error_code="RISK_CONTROL", error_message="风控", created_at=now, finished_at=now,
        )
    )
    db_session.commit()

    response = registered_client.post(f"/api/conditions/{condition.id}/crawl")
    assert response.status_code == 429
    detail = response.json()["detail"]
    assert detail["code"] == "RISK_COOLDOWN"
    assert "风控冷却中" in detail["message"]
    db_session.expire_all()
    jobs = list(db_session.scalars(select(CrawlJob).where(CrawlJob.condition_id == condition.id)).all())
    assert len(jobs) == 1  # 没有生成新任务


def test_retry_and_run_schedule_now_are_blocked_by_gate(registered_client, db_session, monkeypatch):
    _enable_gate(monkeypatch, cooldown=0, min_interval=60, daily=0)
    monkeypatch.setattr("app.api_manage.crawl_manager.submit", lambda _job_id: None)
    condition = _condition(db_session, "api-interval")
    now = utcnow()
    old = CrawlJob(condition_id=condition.id, trigger="manual", status="success", stage="完成", created_at=now - timedelta(minutes=5), finished_at=now - timedelta(minutes=5))
    db_session.add(old)
    schedule = ScheduledTask(name="闸门定时", condition_id=condition.id, enabled=True, interval_minutes=30, next_run_at=now)
    db_session.add(schedule)
    db_session.commit()

    retried = registered_client.post(f"/api/jobs/{old.id}/retry")
    assert retried.status_code == 429
    assert retried.json()["detail"]["code"] == "MIN_INTERVAL"

    run_now = registered_client.post(f"/api/schedules/{schedule.id}/run")
    assert run_now.status_code == 429
    assert run_now.json()["detail"]["code"] == "MIN_INTERVAL"
    db_session.expire_all()
    assert db_session.scalar(select(CrawlJob).where(CrawlJob.id == old.id)) is not None


def test_scheduler_tick_postpones_due_task_during_cooldown(db_session, monkeypatch):
    _enable_gate(monkeypatch, cooldown=120, min_interval=0, daily=0)
    submitted: list[int] = []
    monkeypatch.setattr(scheduler_module.crawl_manager, "submit", lambda job_id: submitted.append(job_id))
    condition = _condition(db_session, "scheduler-cooldown")
    now = utcnow()
    db_session.add(
        CrawlJob(condition_id=condition.id, trigger="manual", status="failed", stage="已停止", risk_detected=True, error_code="RISK_CONTROL", created_at=now, finished_at=now)
    )
    task = ScheduledTask(name="冷却期定时", condition_id=condition.id, enabled=True, interval_minutes=30, next_run_at=now - timedelta(minutes=1))
    db_session.add(task)
    db_session.commit()

    scheduler_module.SchedulerService().tick(now=now)
    db_session.expire_all()
    refreshed = db_session.get(ScheduledTask, task.id)
    assert refreshed.next_run_at is not None and refreshed.next_run_at > now
    assert submitted == []

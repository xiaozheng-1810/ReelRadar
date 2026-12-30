from __future__ import annotations

from datetime import timedelta
from dataclasses import replace

import pytest

import app.services.jobs as jobs_module
from app.config import settings
from app.models import Condition, CrawlJob
from app.services.crawl_gate import CrawlGateRejected, check_real_crawl_gate, evaluate_crawl_gate
from app.services.jobs import CrawlManager
from app.utils import utcnow


def _condition(db, label: str) -> Condition:
    condition = Condition(name=f"闸门条件-{label}", filters={"category": "食品饮料"}, fingerprint=f"gate-fingerprint-{label}", owner_id=None)
    db.add(condition)
    db.flush()
    return condition


def _job(db, condition: Condition, *, now, status="success", trigger="manual", risk=False, error_code=None, finished_at=None) -> CrawlJob:
    job = CrawlJob(
        condition_id=condition.id,
        trigger=trigger,
        status=status,
        stage="完成",
        risk_detected=risk,
        error_code=error_code,
        created_at=now,
        finished_at=finished_at if finished_at is not None else now,
        total_items=10,
    )
    db.add(job)
    db.flush()
    return job


def _patch_limits(monkeypatch, *, cooldown=120, min_interval=60, daily=2):
    monkeypatch.setattr(
        "app.services.crawl_gate.settings",
        replace(settings, real_crawl_cooldown_minutes=cooldown, real_crawl_min_interval_minutes=min_interval, real_crawl_daily_limit=daily),
    )


def test_gate_allows_when_no_history(db_session, monkeypatch):
    _patch_limits(monkeypatch)
    monkeypatch.delenv("CMM_MOCK_CRAWL", raising=False)
    result = evaluate_crawl_gate(db_session, now=utcnow())
    assert result["allowed"] is True
    assert result["mock"] is False
    check_real_crawl_gate(db_session, now=utcnow())


def test_default_env_limits(monkeypatch):
    monkeypatch.delenv("CMM_RISK_COOLDOWN_MINUTES", raising=False)
    monkeypatch.delenv("CMM_REAL_CRAWL_MIN_INTERVAL_MINUTES", raising=False)
    monkeypatch.delenv("CMM_REAL_CRAWL_DAILY_LIMIT", raising=False)
    from app.config import load_settings

    loaded = load_settings()
    assert loaded.real_crawl_cooldown_minutes == 120
    assert loaded.real_crawl_min_interval_minutes == 60
    assert loaded.real_crawl_daily_limit == 2


def test_gate_blocks_during_risk_cooldown(db_session, monkeypatch):
    _patch_limits(monkeypatch, cooldown=120)
    monkeypatch.delenv("CMM_MOCK_CRAWL", raising=False)
    condition = _condition(db_session, "cooldown")
    now = utcnow()
    _job(db_session, condition, now=now - timedelta(minutes=10), status="failed", risk=True, error_code="RISK_CONTROL")
    db_session.commit()

    result = evaluate_crawl_gate(db_session, now=now)
    assert result["allowed"] is False
    assert result["code"] == "RISK_COOLDOWN"
    assert "冷却" in result["message"]
    assert "未发出任何平台请求" in result["message"]
    assert result["details"]["remaining_seconds"] > 0
    with pytest.raises(CrawlGateRejected) as exc_info:
        check_real_crawl_gate(db_session, now=now)
    assert exc_info.value.code == "RISK_COOLDOWN"


def test_gate_allows_after_risk_cooldown(db_session, monkeypatch):
    _patch_limits(monkeypatch, cooldown=120, min_interval=0, daily=0)
    monkeypatch.delenv("CMM_MOCK_CRAWL", raising=False)
    condition = _condition(db_session, "cooldown-done")
    now = utcnow()
    _job(db_session, condition, now=now - timedelta(minutes=121), status="failed", risk=True, error_code="RISK_CONTROL")
    db_session.commit()
    assert evaluate_crawl_gate(db_session, now=now)["allowed"] is True


def test_gate_blocks_within_min_interval_and_allows_after(db_session, monkeypatch):
    _patch_limits(monkeypatch, cooldown=0, min_interval=60, daily=0)
    monkeypatch.delenv("CMM_MOCK_CRAWL", raising=False)
    condition = _condition(db_session, "interval")
    now = utcnow()
    _job(db_session, condition, now=now - timedelta(minutes=20), status="success")
    db_session.commit()

    result = evaluate_crawl_gate(db_session, now=now)
    assert result["allowed"] is False
    assert result["code"] == "MIN_INTERVAL"
    assert "不足 60 分钟" in result["message"]

    # 间隔边界：到达 60 分钟后允许。
    assert evaluate_crawl_gate(db_session, now=now + timedelta(minutes=40))["allowed"] is True


def test_gate_blocks_at_daily_limit_and_excludes_gate_rejections(db_session, monkeypatch):
    _patch_limits(monkeypatch, cooldown=0, min_interval=0, daily=2)
    monkeypatch.delenv("CMM_MOCK_CRAWL", raising=False)
    condition = _condition(db_session, "daily")
    now = utcnow()
    _job(db_session, condition, now=now - timedelta(hours=3), status="success")
    _job(db_session, condition, now=now - timedelta(hours=2), status="failed", risk=True, error_code="RISK_CONTROL")
    # 仅被本地闸门拦下的任务不应计入次数。
    _job(db_session, condition, now=now - timedelta(hours=1), status="failed", error_code="DAILY_LIMIT")
    db_session.commit()

    result = evaluate_crawl_gate(db_session, now=now)
    assert result["allowed"] is False
    assert result["code"] == "DAILY_LIMIT"
    assert "2/2" in result["message"]
    assert result["details"]["used_today"] == 2


def test_mock_mode_bypasses_gate(db_session, monkeypatch):
    _patch_limits(monkeypatch, cooldown=120, min_interval=60, daily=2)
    monkeypatch.setenv("CMM_MOCK_CRAWL", "1")
    condition = _condition(db_session, "mock")
    now = utcnow()
    _job(db_session, condition, now=now - timedelta(minutes=5), status="failed", risk=True, error_code="RISK_CONTROL")
    db_session.commit()
    result = evaluate_crawl_gate(db_session, now=now)
    assert result["allowed"] is True
    assert result["mock"] is True
    check_real_crawl_gate(db_session, now=now)


def test_runtime_job_gate_blocks_before_target_crawler_runs(db_session, monkeypatch):
    _patch_limits(monkeypatch, cooldown=0, min_interval=60, daily=0)
    monkeypatch.delenv("CMM_MOCK_CRAWL", raising=False)
    manager = CrawlManager()
    called: list[int] = []

    class FakeCrawler:
        def __init__(self, _options, job_id):
            called.append(job_id)
            self.logger = None

        def cleanup_incoming(self):
            return None

        def crawl(self, *_args, **_kwargs):
            return {"items": [], "total_results": 0}

    monkeypatch.setattr(jobs_module, "TargetCrawler", FakeCrawler)
    condition = _condition(db_session, "runtime")
    now = utcnow()
    _job(db_session, condition, now=now - timedelta(minutes=5), status="success")
    queued = _job(db_session, condition, now=now, status="queued", finished_at=None)
    db_session.commit()

    manager.submit(queued.id)
    import time

    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        db_session.expire_all()
        current = db_session.get(CrawlJob, queued.id)
        if current and current.status == "failed":
            break
        time.sleep(0.02)
    current = db_session.get(CrawlJob, queued.id)
    assert current.status == "failed"
    assert current.error_code == "MIN_INTERVAL"
    assert current.stage == "本地保护暂停"
    assert "未发出任何平台请求" in (current.error_message or "")
    assert called == []
    manager.shutdown()

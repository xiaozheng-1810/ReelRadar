from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

import app.services.scheduler as scheduler_module
from app.models import Condition, CrawlJob, ScheduledTask
from app.utils import utcnow


def _condition(db, label: str) -> Condition:
    condition = Condition(name=f"API条件-{label}", filters={"category": "食品饮料"}, fingerprint=f"api-job-fingerprint-{label}", owner_id=None)
    db.add(condition)
    db.commit()
    return condition


def test_job_api_start_duplicate_cancel_retry_and_risk_confirmation(registered_client, db_session, monkeypatch):
    monkeypatch.setattr("app.api_manage.crawl_manager.submit", lambda _job_id: None)
    condition = _condition(db_session, "jobs")
    started = registered_client.post(f"/api/conditions/{condition.id}/crawl")
    assert started.status_code == 200, started.text
    job_id = started.json()["job"]["id"]
    duplicate = registered_client.post(f"/api/conditions/{condition.id}/crawl")
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["job_id"] == job_id

    listed = registered_client.get("/api/jobs")
    assert listed.status_code == 200
    assert any(item["id"] == job_id for item in listed.json()["items"])
    detail = registered_client.get(f"/api/jobs/{job_id}")
    assert detail.status_code == 200
    assert detail.json()["job"]["status"] == "queued"
    assert detail.json()["job"]["logs"] == []

    cancelled = registered_client.post(f"/api/jobs/{job_id}/cancel")
    assert cancelled.status_code == 200
    assert registered_client.get(f"/api/jobs/{job_id}").json()["job"]["status"] == "cancelled"

    retried = registered_client.post(f"/api/jobs/{job_id}/retry")
    assert retried.status_code == 200, retried.text
    assert retried.json()["job"]["status"] == "queued"
    assert retried.json()["job"]["id"] != job_id

    risk_condition = _condition(db_session, "risk")
    risk_job = CrawlJob(
        condition_id=risk_condition.id,
        trigger="manual",
        status="failed",
        stage="已停止",
        error_code="RISK_CONTROL",
        error_message="目标站点返回 HTTP 429",
        risk_detected=True,
    )
    db_session.add(risk_job)
    db_session.commit()
    blocked = registered_client.post(f"/api/jobs/{risk_job.id}/retry")
    assert blocked.status_code == 409
    assert "风控" in blocked.json()["detail"]
    confirmed = registered_client.post(f"/api/jobs/{risk_job.id}/retry?confirm_risk=true")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["job"]["status"] == "queued"


def test_schedule_api_crud_run_now_and_condition_delete_pauses(registered_client, db_session, monkeypatch):
    condition = _condition(db_session, "schedule")
    created = registered_client.post(
        "/api/schedules",
        json={"name": "定时抓取", "condition_id": condition.id, "enabled": True, "interval_minutes": 30},
    )
    assert created.status_code == 200, created.text
    schedule = created.json()["schedule"]
    assert schedule["interval_minutes"] == 30
    assert schedule["enabled"] is True
    assert schedule["next_run_at"].endswith("Z")

    too_short = registered_client.post(
        "/api/schedules",
        json={"name": "过短", "condition_id": condition.id, "enabled": True, "interval_minutes": 14},
    )
    assert too_short.status_code == 422

    listed = registered_client.get("/api/schedules")
    assert listed.status_code == 200
    assert any(item["id"] == schedule["id"] for item in listed.json()["items"])
    assert listed.json()["min_interval_minutes"] == 15

    updated = registered_client.put(
        f"/api/schedules/{schedule['id']}",
        json={"interval_minutes": 60, "enabled": False},
    )
    assert updated.status_code == 200
    assert updated.json()["schedule"]["interval_minutes"] == 60
    assert updated.json()["schedule"]["enabled"] is False
    assert updated.json()["schedule"]["next_run_at"] is not None

    monkeypatch.setattr(scheduler_module.crawl_manager, "submit", lambda _job_id: None)
    run_now = registered_client.post(f"/api/schedules/{schedule['id']}/run")
    assert run_now.status_code == 200, run_now.text
    assert run_now.json()["job"]["trigger"] == "schedule"
    db_session.expire_all()
    task = db_session.get(ScheduledTask, schedule["id"])
    assert task.last_job_id == run_now.json()["job"]["id"]

    second_condition = _condition(db_session, "schedule-delete")
    second = registered_client.post(
        "/api/schedules",
        json={"name": "随条件删除", "condition_id": second_condition.id, "enabled": True, "interval_minutes": 30},
    )
    assert second.status_code == 200
    second_id = second.json()["schedule"]["id"]
    assert registered_client.delete(f"/api/conditions/{second_condition.id}").status_code == 200
    db_session.expire_all()
    assert db_session.get(ScheduledTask, second_id).enabled is False

    assert registered_client.delete(f"/api/schedules/{schedule['id']}").status_code == 200
    assert all(item["id"] != schedule["id"] for item in registered_client.get("/api/schedules").json()["items"])

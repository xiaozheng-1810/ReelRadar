from __future__ import annotations

import logging
import threading
from datetime import timedelta

from sqlalchemy import select

from ..database import SessionLocal
from ..models import Condition, CrawlJob, ScheduledTask
from ..utils import utcnow
from .crawl_gate import evaluate_crawl_gate
from .jobs import crawl_manager

logger = logging.getLogger(__name__)


class SchedulerService:
    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, name="schedule-dispatcher", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)

    def _loop(self) -> None:
        while not self._stop_event.wait(8):
            try:
                self.tick()
            except Exception:
                # Scheduler errors must not terminate the web process.
                continue

    def due_tasks(self, db, now=None) -> list[ScheduledTask]:
        now = now or utcnow()
        tasks = list(db.scalars(select(ScheduledTask).where(ScheduledTask.enabled.is_(True))).all())
        return [task for task in tasks if task.next_run_at is None or task.next_run_at <= now]

    def active_job_for_condition(self, db, condition_id: int) -> CrawlJob | None:
        return db.scalar(
            select(CrawlJob)
            .where(CrawlJob.condition_id == condition_id, CrawlJob.status.in_(["queued", "running"]))
            .order_by(CrawlJob.id.desc())
            .limit(1)
        )

    def enqueue_task(self, db, task: ScheduledTask, *, trigger: str = "schedule", user_id: int | None = None, now=None) -> CrawlJob | None:
        now = now or utcnow()
        condition = db.get(Condition, task.condition_id)
        if not condition or condition.deleted_at is not None:
            task.enabled = False
            db.commit()
            return None
        active = self.active_job_for_condition(db, task.condition_id)
        if active:
            task.next_run_at = now + timedelta(minutes=5)
            db.commit()
            return active
        gate = evaluate_crawl_gate(db, now=now)
        if not gate.get("allowed"):
            # 风控冷却/最小间隔/每日上限期间不自动发起；把下次检查时间推迟，等人工确认后再启用。
            delay_minutes = 15
            remaining = (gate.get("details") or {}).get("remaining_seconds")
            if isinstance(remaining, (int, float)) and remaining > 0:
                delay_minutes = max(15, min(120, int(remaining // 60) + 1))
            task.next_run_at = now + timedelta(minutes=delay_minutes)
            db.commit()
            logger.info("定时任务暂缓入队：%s（%s）", gate.get("code"), gate.get("message"))
            return None
        job = CrawlJob(
            condition_id=task.condition_id,
            created_by_id=user_id if user_id is not None else task.created_by_id,
            trigger=trigger,
            status="queued",
            progress=0,
            stage="等待执行",
            message="定时任务已入队",
            total_items=10,
            created_at=now,
        )
        db.add(job)
        db.flush()
        task.last_run_at = now
        task.last_job_id = job.id
        task.next_run_at = now + timedelta(minutes=max(15, int(task.interval_minutes or 120)))
        db.commit()
        crawl_manager.submit(job.id)
        return job

    def tick(self, now=None) -> None:
        db = SessionLocal()
        try:
            for task in self.due_tasks(db, now=now):
                self.enqueue_task(db, task, trigger="schedule", now=now)
        finally:
            db.close()


scheduler_service = SchedulerService()

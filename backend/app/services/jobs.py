from __future__ import annotations

import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from sqlalchemy import select

from ..database import SessionLocal
from ..models import Condition, CrawlJob, CrawlLog, CrawlSnapshot, ErrorLog, ScheduledTask
from ..utils import redact, utcnow
from .crawler import CrawlCancelled, CrawlError, RiskControl, TargetCrawler, TargetLoginRequired
from .crawl_gate import CrawlGateRejected, check_real_crawl_gate
from .library import persist_crawl_result
from .runtime import get_runtime_options, set_target_session_status


class CrawlManager:
    def __init__(self) -> None:
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="crawl-worker")
        self._cancel_events: dict[int, threading.Event] = {}
        self._lock = threading.Lock()

    def submit(self, job_id: int) -> None:
        event = threading.Event()
        with self._lock:
            self._cancel_events[job_id] = event
        self._executor.submit(self._run_job, job_id, event)

    def cancel(self, job_id: int) -> bool:
        with self._lock:
            event = self._cancel_events.get(job_id)
            if event:
                event.set()
        db = SessionLocal()
        try:
            job = db.get(CrawlJob, job_id)
            if not job or job.status not in {"queued", "running"}:
                return False
            job.cancel_requested = True
            if job.status == "queued":
                job.status = "cancelled"
                job.stage = "已取消"
                job.message = "任务在排队阶段已取消"
                job.finished_at = utcnow()
                self._add_log(db, job, "warning", "任务在排队阶段被用户取消")
            db.commit()
            return True
        finally:
            db.close()

    def is_active(self, job_id: int) -> bool:
        with self._lock:
            return job_id in self._cancel_events

    def active_count(self) -> int:
        with self._lock:
            return len(self._cancel_events)

    @property
    def max_workers(self) -> int:
        return int(self._executor._max_workers)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=True)

    def recover_stuck_jobs(self) -> int:
        db = SessionLocal()
        try:
            jobs = list(db.scalars(select(CrawlJob).where(CrawlJob.status.in_(["queued", "running"]))).all())
            for job in jobs:
                job.status = "failed"
                job.stage = "已中断"
                job.error_code = "APP_RESTARTED"
                job.error_message = "应用在执行过程中重启，任务已中断，请重新发起。"
                job.message = job.error_message
                job.finished_at = utcnow()
            db.commit()
            return len(jobs)
        finally:
            db.close()

    @staticmethod
    def _add_log(db, job: CrawlJob, level: str, message: str, details: dict[str, Any] | None = None) -> None:
        db.add(CrawlLog(job_id=job.id, level=level[:16], message=message[:2000], details=redact(details or {}), created_at=utcnow()))

    def _run_job(self, job_id: int, cancel_event: threading.Event) -> None:
        db = SessionLocal()
        crawler: TargetCrawler | None = None
        try:
            job = db.get(CrawlJob, job_id)
            if not job:
                return
            if job.cancel_requested or cancel_event.is_set():
                job.status = "cancelled"
                job.stage = "已取消"
                job.message = "任务在开始前已取消"
                job.finished_at = utcnow()
                db.commit()
                return
            condition = db.get(Condition, job.condition_id) if job.condition_id else None
            if not condition or condition.deleted_at is not None:
                job.status = "failed"
                job.stage = "条件不存在"
                job.error_code = "CONDITION_NOT_FOUND"
                job.error_message = "抓取条件已被删除，无法执行任务。"
                job.finished_at = utcnow()
                db.commit()
                return

            try:
                check_real_crawl_gate(db, exclude_job_id=job.id)
            except CrawlGateRejected as exc:
                db.rollback()
                job = db.get(CrawlJob, job_id)
                if job:
                    job.status = "failed"
                    job.stage = "本地保护暂停"
                    job.error_code = exc.code
                    job.error_message = exc.message
                    job.message = exc.message
                    job.finished_at = utcnow()
                    self._add_log(db, job, "warning", exc.message, exc.details)
                    db.commit()
                return

            job.status = "running"
            job.started_at = utcnow()
            job.progress = 2
            job.stage = "准备抓取环境"
            job.message = "任务已启动"
            db.commit()
            self._add_log(db, job, "info", "开始执行抓取任务")
            db.commit()

            runtime = get_runtime_options(db)
            crawler = TargetCrawler(runtime, job.id)

            def log_callback(level: str, message: str, details: dict[str, Any] | None = None) -> None:
                self._add_log(db, job, level, message, details or {})
                job.message = message[:500]
                db.commit()

            def progress_callback(value: int, stage: str) -> None:
                job.progress = max(0, min(99, int(value)))
                job.stage = stage[:120]
                job.message = stage[:500]
                db.commit()

            crawler.logger = log_callback
            result = crawler.crawl(condition.filters or {}, cancel_event=cancel_event, progress_callback=progress_callback)
            if cancel_event.is_set():
                raise CrawlCancelled()
            job.progress = 97
            job.stage = "写入本地作品库"
            job.message = "正在生成榜单快照并更新本地作品库"
            db.commit()
            self._add_log(db, job, "info", "开始写入本地作品库和榜单快照")
            db.commit()
            snapshot = persist_crawl_result(db, condition.id, job, result)
            snapshot.filters_snapshot = result.get("filters_applied") or {}
            summary = snapshot.summary or {}
            job.status = "success"
            job.progress = 100
            job.stage = "抓取与本地更新完成"
            job.message = (
                f"已更新前 {snapshot.summary.get('top_n', 0)} 条：新增 {summary.get('new_count', 0)}，"
                f"保留 {summary.get('retained_count', 0)}，移出 {summary.get('dropped_count', 0)}；"
                f"视频文件成功 {summary.get('video_downloaded', 0)} 条"
            )
            job.finished_at = utcnow()
            self._add_log(db, job, "success", job.message, summary)
            set_target_session_status(db, "logged_in", "目标站点会话有效")
            db.commit()
        except CrawlCancelled as exc:
            db.rollback()
            self._mark_failure(db, job_id, "cancelled", "CANCELLED", exc.message, risk=False)
        except TargetLoginRequired as exc:
            db.rollback()
            self._mark_failure(db, job_id, "failed", exc.code, exc.message, risk=False, details=exc.details)
            try:
                set_target_session_status(db, "login_required", exc.message)
            except Exception:
                db.rollback()
        except RiskControl as exc:
            db.rollback()
            paused_schedules = self._pause_risk_schedules(db, job_id)
            message = exc.message
            if paused_schedules:
                message = f"{exc.message}；已暂停该条件关联的定时任务（{paused_schedules} 个），需人工确认后手动启用。"
            self._mark_failure(db, job_id, "failed", exc.code, message, risk=True, details=exc.details)
        except CrawlError as exc:
            db.rollback()
            self._mark_failure(db, job_id, "failed", exc.code, exc.message, risk=False, details=exc.details)
        except Exception as exc:
            db.rollback()
            detail = {"exception": str(exc)[:500], "traceback": traceback.format_exc()[-2500:]}
            self._mark_failure(db, job_id, "failed", "CRAWL_FAILED", f"抓取失败：{str(exc)[:300]}", risk=False, details=detail)
        finally:
            try:
                if crawler:
                    crawler.cleanup_incoming()
            except Exception:
                pass
            with self._lock:
                self._cancel_events.pop(job_id, None)
            db.close()

    def _mark_failure(self, db, job_id: int, status: str, code: str, message: str, *, risk: bool, details: dict[str, Any] | None = None) -> None:
        job = db.get(CrawlJob, job_id)
        if not job:
            return
        job.status = status
        job.stage = "已取消" if status == "cancelled" else "已停止"
        job.error_code = code
        job.error_message = message
        job.message = message
        job.risk_detected = bool(risk)
        job.finished_at = utcnow()
        self._add_log(db, job, "warning" if status == "cancelled" else "error", message, details or {})
        if status != "cancelled":
            db.add(ErrorLog(job_id=job.id, code=code, message=message, details=redact(details or {}), created_at=utcnow()))
            if risk:
                # Never auto-retry a risk-control stop. The operator must review and manually retry later.
                job.progress = min(job.progress, 99)
        db.commit()

    def _pause_risk_schedules(self, db, job_id: int) -> int:
        """风控停止后暂停同条件下已启用的定时任务，避免下一周期自动再次抓取。"""
        job = db.get(CrawlJob, job_id)
        if not job or not job.condition_id:
            return 0
        tasks = list(
            db.scalars(
                select(ScheduledTask).where(
                    ScheduledTask.condition_id == job.condition_id,
                    ScheduledTask.enabled.is_(True),
                )
            ).all()
        )
        for task in tasks:
            task.enabled = False
            task.next_run_at = None
        if tasks:
            self._add_log(db, job, "warning", f"已暂停 {len(tasks)} 个关联定时任务，避免风控后自动再次抓取；需人工确认后手动启用")
        return len(tasks)


crawl_manager = CrawlManager()

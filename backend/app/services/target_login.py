from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from ..config import settings
from ..database import SessionLocal
from .crawler import chrome_executable
from .runtime import set_target_session_status


_login_thread: threading.Thread | None = None
_login_lock = threading.Lock()
_login_message = ""


def login_running() -> bool:
    return bool(_login_thread and _login_thread.is_alive())


def _set_status(status: str, message: str) -> None:
    db = SessionLocal()
    try:
        set_target_session_status(db, status, message)
    except Exception:
        db.rollback()
    finally:
        db.close()


def _verify_target(page) -> bool:
    try:
        body = page.locator("body").inner_text(timeout=3000)
    except Exception:
        body = ""
    if "密码登录" in body and "请输入11位手机号" in body:
        return False
    try:
        return page.locator(".search-menu, .card-item").count() > 0
    except Exception:
        return False


def run_interactive_login(*, timeout_seconds: int | None = None, headless: bool = False) -> dict[str, str]:
    """Open a headed browser, optionally auto-fill env credentials, and wait for login.

    Password values are only held in process memory and typed into the official page.
    They are never logged or persisted.
    """
    timeout = timeout_seconds or int(os.getenv("CMM_TARGET_LOGIN_TIMEOUT", "240"))
    _set_status("logging_in", "正在打开目标站点登录窗口，请在弹出的浏览器中完成登录")
    playwright = browser = None
    try:
        from playwright.sync_api import sync_playwright

        playwright = sync_playwright().start()
        launch_kwargs = {"headless": headless, "args": ["--no-first-run", "--no-default-browser-check", "--disable-blink-features=AutomationControlled"]}
        executable = chrome_executable()
        if executable:
            launch_kwargs["executable_path"] = executable
        browser = playwright.chromium.launch(**launch_kwargs)
        ctx_kwargs = {"viewport": {"width": 1440, "height": 950}, "locale": "zh-CN"}
        if settings.target_state_path.exists():
            ctx_kwargs["storage_state"] = str(settings.target_state_path)
        context = browser.new_context(**ctx_kwargs)
        page = context.new_page()
        page.set_default_timeout(18000)
        page.goto(settings.target_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
        if "/login" in page.url:
            phone = (os.getenv("CMM_TARGET_PHONE") or os.getenv("CMM_USER") or "").strip()
            password = os.getenv("CMM_TARGET_PASSWORD") or os.getenv("CMM_PASS") or ""
            if phone and password:
                try:
                    page.locator('input[placeholder="请输入11位手机号"]').fill(phone)
                    page.locator('input[placeholder="请输入密码"]').fill(password)
                    boxes = page.locator("input.el-checkbox__original")
                    if boxes.count() > 1 and not boxes.nth(1).is_checked():
                        try:
                            boxes.nth(1).locator("xpath=..").click(force=True)
                        except Exception:
                            boxes.nth(1).check(force=True)
                    page.get_by_role("button", name="登录", exact=True).first.click(timeout=8000)
                except Exception:
                    # Manual completion remains available in the visible browser.
                    pass
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                try:
                    if "/login" not in page.url:
                        break
                except Exception:
                    break
                page.wait_for_timeout(700)
            if "/login" in page.url:
                raise RuntimeError("等待登录超时。请重新点击登录并在弹出的浏览器中完成登录或安全验证。")
            try:
                page.goto(settings.target_url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(6000)
            except Exception:
                pass
        if not _verify_target(page):
            # Give a slow SPA a little more time before declaring failure.
            page.wait_for_timeout(5000)
        if not _verify_target(page):
            raise RuntimeError("登录后仍未进入目标素材页，请确认账号具有直播引流素材权限。")
        settings.target_state_path.parent.mkdir(parents=True, exist_ok=True)
        context.storage_state(path=str(settings.target_state_path))
        _set_status("logged_in", "目标站点登录成功，会话已安全保存在本机")
        return {"status": "logged_in", "message": "目标站点登录成功"}
    except Exception as exc:
        message = str(exc)[:400]
        _set_status("login_failed", message)
        return {"status": "login_failed", "message": message}
    finally:
        try:
            if browser:
                browser.close()
        except Exception:
            pass
        try:
            if playwright:
                playwright.stop()
        except Exception:
            pass


def start_interactive_login() -> tuple[bool, str]:
    global _login_thread
    with _login_lock:
        if login_running():
            return False, "登录窗口已经打开，请在弹出的浏览器中完成操作。"
        _set_status("logging_in", "正在打开目标站点登录窗口")
        _login_thread = threading.Thread(target=run_interactive_login, name="target-login", daemon=True)
        _login_thread.start()
        return True, "已打开目标站点登录窗口，请在弹出的浏览器中完成登录或安全验证。"


def clear_target_session() -> None:
    try:
        if settings.target_state_path.exists():
            settings.target_state_path.unlink()
    except Exception:
        pass
    _set_status("login_required", "目标站点会话已清除，请重新登录")

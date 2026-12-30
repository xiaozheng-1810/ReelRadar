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


def _page_text(page) -> str:
    try:
        return page.locator("body").inner_text(timeout=3000) or ""
    except Exception:
        return ""


def _is_guest_page(page) -> bool:
    """游客页同样会渲染 .search-menu 和少量示例卡片，不能用这两个选择器判断已登录。"""
    if "注册/登录" in _page_text(page):
        return True
    try:
        return page.locator(".btn-login").count() > 0
    except Exception:
        return False


def _observe_search_response(response, state: dict) -> None:
    """记录搜索接口是否返回登录失效/权限不足，避免把游客页当成已登录。"""
    try:
        if "/v1/live/search" not in response.url:
            return
    except Exception:
        return
    if response.status in (403, 429):
        state["risk_stop"] = f"HTTP {response.status}"
    try:
        payload = response.json()
    except Exception:
        return
    if not isinstance(payload, dict):
        return
    code = payload.get("code")
    message = str(payload.get("msg") or "")
    if code == 180027 or any(
        marker in message for marker in ("自动化读取", "批量读取", "批量或自动化", "批量/自动化", "数据抓取行为")
    ):
        state["risk_stop"] = "自动化读取风控"
    if code == 180200 or "权限不足" in message:
        state["permission_denied"] = True


def _verify_target(page, search_state: dict | None = None) -> bool:
    try:
        current_url = page.url or ""
    except Exception:
        current_url = ""
    if "/login" in current_url:
        return False
    text = _page_text(page)
    if "注册/登录" in text or "短信登录/注册" in text:
        return False
    if "密码登录" in text and "请输入11位手机号" in text:
        return False
    if search_state and search_state.get("permission_denied"):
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
        search_state: dict = {}
        page.on("response", lambda response: _observe_search_response(response, search_state))
        page.goto(settings.target_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
        if "/login" not in page.url and _is_guest_page(page):
            # 保存的会话可能已过期，目标页退化成游客页。点击页面上的登录入口，
            # 让用户在可见窗口里用官方登录页重新登录，而不是把游客页当成已登录。
            try:
                entry = page.locator(".btn-login").first
                if entry.count() == 0:
                    entry = page.get_by_text("注册/登录", exact=False).first
                entry.click(timeout=8000)
            except Exception as exc:
                raise RuntimeError("目标站点登录已失效，且未能打开登录入口。请在「系统设置」中重新登录后再试。") from exc
            page.wait_for_timeout(2500)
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
            # 重新进入目标页后以新的搜索响应为准，不沿用登录前的游客响应。
            search_state.clear()
            try:
                page.goto(settings.target_url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(6000)
            except Exception:
                pass
        if not _verify_target(page, search_state):
            # Give a slow SPA a little more time before declaring failure.
            page.wait_for_timeout(5000)
        if search_state.get("permission_denied"):
            raise RuntimeError("目标站点仍提示权限不足或登录已失效，未保存会话。请在登录窗口完成登录后重试。")
        if search_state.get("risk_stop"):
            if search_state["risk_stop"] == "自动化读取风控":
                raise RuntimeError("平台检测到自动化读取，已停止登录探测，未自动重试，未保存会话。请人工确认平台风控状态后再操作。")
            raise RuntimeError(f"目标站点触发风控（{search_state['risk_stop']}），已停止登录探测，未自动重试，未保存会话。请人工确认平台风控状态后再操作。")
        if not _verify_target(page, search_state):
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

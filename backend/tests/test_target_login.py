from __future__ import annotations

import json
from pathlib import Path

import pytest

import playwright.sync_api as playwright_sync_api
from app.config import settings
from app.database import SessionLocal
from app.services.runtime import get_target_session_status
from app.services.target_login import clear_target_session, run_interactive_login


class FakeLocator:
    def __init__(self, page, selector: str, *, count_value: int = 1, body_text: str = ""):
        self.page = page
        self.selector = selector
        self.count_value = count_value
        self.body_text = body_text
        self.first = self

    def fill(self, value):
        self.page.filled.append((self.selector, value))

    def count(self):
        return self.count_value

    def nth(self, _index):
        return self

    def is_checked(self):
        return False

    def locator(self, _selector):
        return self

    def click(self, timeout=None):
        if self.selector == ".btn-login":
            self.page.guest_clicked = True
            self.page.url = "https://cy.chanmama.com/login"
            if self.page.guest_relogin:
                # 模拟用户在可见登录窗口完成登录后回到目标素材页。
                self.page.guest_mode = False
                self.page.login_clicked = True
                self.page.url = self.page.target_url
            if self.page.permission_denied_after_login:
                self.page.emit_search_response({"code": 180200, "msg": "权限不足"})
            if self.page.automation_risk_after_login:
                self.page.emit_search_response(
                    {"code": 180027, "msg": "检测到当前操作包含批量或自动化读取产品数据的行为"}
                )
        return None

    def check(self, **_kwargs):
        return None

    def inner_text(self, timeout=None):
        return self.body_text


class FakeButton:
    def __init__(self, page):
        self.page = page
        self.first = self

    def click(self, timeout=None):
        self.page.login_clicked = True
        if not self.page.manual_verification:
            self.page.url = "https://cy.chanmama.com/workbench/"


class FakePage:
    def __init__(self):
        self.url = settings.target_url
        self.target_url = settings.target_url
        self.login_clicked = False
        self.manual_verification = False
        self.filled: list[tuple[str, str]] = []
        self.guest_mode = False
        self.guest_clicked = False
        self.guest_relogin = False
        self.permission_denied_after_login = False
        self.automation_risk_after_login = False
        self.response_callbacks: list = []

    def on(self, _event, callback):
        self.response_callbacks.append(callback)
        return None

    def emit_search_response(self, payload: dict):
        class _Response:
            url = "https://cy.chanmama.com/v1/live/search"
            status = 200

            @staticmethod
            def json():
                return payload

        for callback in self.response_callbacks:
            callback(_Response())

    def set_default_timeout(self, _timeout):
        return None

    def goto(self, url, **_kwargs):
        if url == settings.target_url and not self.login_clicked and not self.guest_mode:
            self.url = "https://cy.chanmama.com/login"
        else:
            self.url = url

    def wait_for_timeout(self, _ms):
        return None

    def locator(self, selector: str):
        if selector == "body":
            if self.url == "https://cy.chanmama.com/login":
                return FakeLocator(self, selector, body_text="密码登录 请输入11位手机号 请输入密码")
            body = "注册/登录" if self.guest_mode else ""
            return FakeLocator(self, selector, body_text=body)
        if selector == ".btn-login":
            return FakeLocator(self, selector, count_value=1 if self.guest_mode else 0)
        if selector == ".search-menu, .card-item":
            return FakeLocator(self, selector, count_value=1 if self.login_clicked or self.guest_mode else 0)
        if selector == "input.el-checkbox__original":
            return FakeLocator(self, selector, count_value=2)
        return FakeLocator(self, selector)

    def get_by_role(self, _role, name=None, exact=None):
        return FakeButton(self)


class FakeContext:
    def __init__(self, page: FakePage):
        self.page = page
        self.storage_paths: list[str] = []

    def new_page(self):
        return self.page

    def storage_state(self, path=None):
        if path:
            self.storage_paths.append(path)
            Path(path).write_text(json.dumps({"cookies": [], "origins": []}), encoding="utf-8")


class FakeBrowser:
    def __init__(self, context: FakeContext):
        self.context = context
        self.closed = False

    def new_context(self, **_kwargs):
        return self.context

    def close(self):
        self.closed = True


class FakeChromium:
    def __init__(self, browser: FakeBrowser):
        self.browser = browser

    def launch(self, **_kwargs):
        return self.browser


class FakeManager:
    def __init__(self, browser: FakeBrowser):
        self.chromium = FakeChromium(browser)
        self.stopped = False

    def start(self):
        return self

    def stop(self):
        self.stopped = True


def _install_fake_playwright(monkeypatch, page: FakePage):
    browser = FakeBrowser(FakeContext(page))
    manager = FakeManager(browser)
    monkeypatch.setattr(playwright_sync_api, "sync_playwright", lambda: manager)
    return manager, browser


def test_interactive_login_autofills_and_saves_verified_session(monkeypatch):
    state_path = settings.target_state_path
    state_path.unlink(missing_ok=True)
    monkeypatch.setenv("CMM_TARGET_PHONE", "unit-phone")
    monkeypatch.setenv("CMM_TARGET_PASSWORD", "unit-password")
    page = FakePage()
    manager, browser = _install_fake_playwright(monkeypatch, page)

    result = run_interactive_login(timeout_seconds=1)

    assert result["status"] == "logged_in"
    assert page.login_clicked is True
    assert ("input[placeholder=\"请输入11位手机号\"]", "unit-phone") in page.filled
    assert ("input[placeholder=\"请输入密码\"]", "unit-password") in page.filled
    assert state_path.exists()
    assert manager.stopped is True
    assert browser.closed is True
    db = SessionLocal()
    try:
        status = get_target_session_status(db)
        assert status["status"] == "logged_in"
        assert status["has_state"] is True
    finally:
        db.close()
    clear_target_session()
    assert not state_path.exists()


def test_interactive_login_timeout_keeps_manual_verification_path(monkeypatch):
    state_path = settings.target_state_path
    state_path.unlink(missing_ok=True)
    monkeypatch.setenv("CMM_TARGET_PHONE", "unit-phone")
    monkeypatch.setenv("CMM_TARGET_PASSWORD", "unit-password")
    monkeypatch.setenv("CMM_TARGET_LOGIN_TIMEOUT", "0")
    page = FakePage()
    page.manual_verification = True
    _install_fake_playwright(monkeypatch, page)

    result = run_interactive_login()

    assert result["status"] == "login_failed"
    assert "登录超时" in result["message"]
    assert not state_path.exists()


def test_guest_page_is_not_treated_as_logged_in_and_reopens_login(monkeypatch):
    """回归：过期会话退化成游客页（仍有 .search-menu 与示例卡片）不能保存为 logged_in。"""
    state_path = settings.target_state_path
    state_path.unlink(missing_ok=True)
    monkeypatch.setenv("CMM_TARGET_LOGIN_TIMEOUT", "0")
    page = FakePage()
    page.guest_mode = True
    _install_fake_playwright(monkeypatch, page)

    result = run_interactive_login()

    assert result["status"] == "login_failed"
    assert page.guest_clicked is True
    assert not state_path.exists()
    db = SessionLocal()
    try:
        assert get_target_session_status(db)["status"] == "login_failed"
    finally:
        db.close()
    clear_target_session()


def test_permission_denied_after_login_is_not_saved_as_logged_in(monkeypatch):
    """回归：登录后搜索接口仍返回权限不足/180200 时不能保存会话。"""
    state_path = settings.target_state_path
    state_path.unlink(missing_ok=True)
    monkeypatch.setenv("CMM_TARGET_LOGIN_TIMEOUT", "0")
    page = FakePage()
    page.guest_mode = True
    page.guest_relogin = True
    page.permission_denied_after_login = True
    _install_fake_playwright(monkeypatch, page)

    result = run_interactive_login()

    assert result["status"] == "login_failed"
    assert "权限不足" in result["message"] or "登录已失效" in result["message"]
    assert not state_path.exists()
    clear_target_session()


def test_automation_risk_after_login_is_not_saved_as_logged_in(monkeypatch):
    """回归：登录后搜索接口返回 180027 自动化读取提示时不能保存会话。"""
    state_path = settings.target_state_path
    state_path.unlink(missing_ok=True)
    monkeypatch.setenv("CMM_TARGET_LOGIN_TIMEOUT", "0")
    page = FakePage()
    page.guest_mode = True
    page.guest_relogin = True
    page.automation_risk_after_login = True
    _install_fake_playwright(monkeypatch, page)

    result = run_interactive_login()

    assert result["status"] == "login_failed"
    assert "自动化读取" in result["message"]
    assert not state_path.exists()
    clear_target_session()

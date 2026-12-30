from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

import app.services.crawler as crawler_module
from app.config import settings
from app.services.crawler import (
    EXTRACT_CARDS_JS,
    CrawlCancelled,
    RiskControl,
    RuntimeOptions,
    TargetCrawler,
    TargetLoginRequired,
    UnsupportedFilter,
    _safe_headers,
    chrome_executable,
)
from app.services.jobs import crawl_manager
from app.utils import parse_count, redact, sha256_bytes


class FakeBodyLocator:
    def __init__(self, text: str):
        self.text = text

    def inner_text(self, timeout=None):
        return self.text


class FakePage:
    def __init__(self, *, body: str = "", url: str | None = None):
        self.body = body
        self.url = url or settings.target_url
        self.waits: list[int] = []

    def wait_for_timeout(self, ms):
        self.waits.append(ms)

    def locator(self, selector: str):
        if selector == "body":
            return FakeBodyLocator(self.body)
        return FakeBodyLocator("")


class FakeRequest:
    def __init__(self, url: str, *, resource_type: str = "media", headers: dict[str, str] | None = None, post_data: str = ""):
        self.url = url
        self.resource_type = resource_type
        self.headers = headers or {}
        self.post_data = post_data

    def all_headers(self):
        return dict(self.headers)


class FakeResponse:
    def __init__(self, status: int, body: bytes, headers: dict[str, str] | None = None):
        self.status = status
        self._body = body
        self.headers = headers or {}

    def body(self):
        return self._body


class FakeRequestContext:
    def __init__(self, responses: list[FakeResponse]):
        self.responses = list(responses)
        self.calls: list[dict] = []

    def get(self, url, headers=None, timeout=None):
        self.calls.append({"url": url, "headers": dict(headers or {}), "timeout": timeout})
        return self.responses.pop(0)


def test_safe_headers_removes_pseudo_headers_and_credentials():
    cleaned = _safe_headers({
        ":authority": "cdn.example",
        ":method": "GET",
        "host": "cdn.example",
        "cookie": "secret-cookie",
        "authorization": "Bearer secret",
        "range": "bytes=0-",
        "user-agent": "unit-agent",
        "referer": "https://cy.chanmama.com/",
    })
    assert ":authority" not in cleaned
    assert ":method" not in cleaned
    assert "host" not in cleaned
    assert "cookie" not in cleaned
    assert "authorization" not in cleaned
    assert cleaned["range"] == "bytes=0-"
    assert cleaned["user-agent"] == "unit-agent"


def test_media_request_capture_extracts_aweme_id_and_sanitizes_headers():
    crawler = TargetCrawler(RuntimeOptions(), job_id=901)
    crawler._capture_media = True
    crawler._on_request(FakeRequest("https://open.douyin.com/player/video?vid=7722097233058958633&autoplay=0", resource_type="document"))
    assert crawler._media_state["aweme_id"] == "7722097233058958633"
    crawler._on_request(
        FakeRequest(
            "https://v95.example.douyinvod.com/path/?mime_type=video_mp4",
            resource_type="media",
            headers={"range": "bytes=0-", "referer": "https://cy.chanmama.com/", "cookie": "secret-cookie", "user-agent": "unit-agent"},
        )
    )
    assert crawler._media_state["mp4_url"].endswith("mime_type=video_mp4")
    assert "cookie" not in crawler._media_state["mp4_headers"]
    assert crawler._media_state["mp4_headers"]["range"] == "bytes=0-"
    assert TargetCrawler._extract_video_id("https://www.douyin.com/aweme/v1/web/aweme/detail/?aweme_id=1234567890") == "1234567890"
    crawler.cleanup_incoming()


def test_login_and_risk_checks_stop_with_explicit_errors():
    crawler = TargetCrawler(RuntimeOptions(), job_id=902)
    with pytest.raises(TargetLoginRequired):
        crawler._raise_if_login_or_risk(FakePage(url="https://cy.chanmama.com/login"))
    with pytest.raises(TargetLoginRequired):
        crawler._raise_if_login_or_risk(FakePage(body="密码登录 请输入11位手机号"))

    crawler.search_responses = [{"status": 429, "code": None, "msg": ""}]
    with pytest.raises(RiskControl):
        crawler._raise_if_login_or_risk(FakePage())

    crawler.search_responses = [{"status": 200, "code": 180200, "msg": "权限不足"}]
    with pytest.raises(TargetLoginRequired):
        crawler._raise_if_login_or_risk(FakePage())

    crawler.search_responses = []
    with pytest.raises(RiskControl):
        crawler._raise_if_login_or_risk(FakePage(body="请完成验证"))
    crawler.cleanup_incoming()


def test_human_pause_is_randomized_and_cancellable(monkeypatch):
    crawler = TargetCrawler(RuntimeOptions(), job_id=903)
    monkeypatch.setattr(crawler_module.random, "uniform", lambda _low, _high: 0.05)
    page = FakePage()
    crawler._human_pause(page, None, "单元测试等待")
    assert page.waits

    cancel_event = threading.Event()
    cancel_event.set()
    with pytest.raises(CrawlCancelled):
        crawler._human_pause(page, cancel_event, "应立即取消")
    crawler.cleanup_incoming()


def test_download_media_handles_full_and_partial_ranges(tmp_path: Path):
    crawler = TargetCrawler(RuntimeOptions(), job_id=904)
    body = b"\x00\x00\x00\x18ftyp" + b"x" * 5000
    context = SimpleNamespace(request=FakeRequestContext([FakeResponse(206, body, {"content-type": "video/mp4", "content-range": f"bytes 0-{len(body)-1}/{len(body)}"})]))
    result = crawler._download_media(context, url="https://cdn.example/video.mp4", headers={}, dest_base=tmp_path / "video", default_ext=".mp4", min_bytes=4096, cancel_event=None)
    assert result["ok"] is True
    assert Path(result["path"]).read_bytes() == body
    assert result["sha256"] == sha256_bytes(body)
    assert len(context.request.calls) == 1
    assert context.request.calls[0]["headers"]["Range"] == "bytes=0-2097151"

    first = b"\x00\x00\x00\x18ftyp" + b"a" * 96
    second = b"b" * 100
    context = SimpleNamespace(
        request=FakeRequestContext(
            [
                FakeResponse(206, first, {"content-type": "video/mp4", "content-range": "bytes 0-99/200"}),
                FakeResponse(206, second, {"content-type": "video/mp4", "content-range": "bytes 100-199/200"}),
            ]
        )
    )
    result = crawler._download_media(context, url="https://cdn.example/part.mp4", headers={}, dest_base=tmp_path / "part", default_ext=".mp4", min_bytes=100, cancel_event=None)
    assert result["ok"] is True
    assert Path(result["path"]).read_bytes() == first + second
    assert len(context.request.calls) == 2
    assert context.request.calls[1]["headers"]["Range"] == "bytes=100-199"

    invalid = SimpleNamespace(request=FakeRequestContext([FakeResponse(200, b"not-a-video" * 20, {"content-type": "video/mp4"})]))
    bad = crawler._download_media(invalid, url="https://cdn.example/bad.mp4", headers={}, dest_base=tmp_path / "bad", default_ext=".mp4", min_bytes=100, cancel_event=None)
    assert bad["ok"] is False
    assert "文件头" in bad["error"]

    denied = SimpleNamespace(request=FakeRequestContext([FakeResponse(403, b"denied", {"content-type": "text/html"})]))
    failed = crawler._download_media(denied, url="https://cdn.example/denied.mp4", headers={}, dest_base=tmp_path / "denied", default_ext=".mp4", min_bytes=100, cancel_event=None)
    assert failed["ok"] is False and failed["status"] == 403
    assert len(denied.request.calls) == 1  # no automatic retry after a denied request
    crawler.cleanup_incoming()


def test_missing_media_identifier_uses_fallback_and_keeps_metadata_error():
    crawler = TargetCrawler(RuntimeOptions(), job_id=908)
    monkey_settings = replace(settings, target_url="https://cy.chanmama.com/")
    import app.services.crawler as module

    original = module.settings
    module.settings = monkey_settings
    try:
        crawler._capture_media_for_card = lambda _page, _index, _event: {"aweme_id": "", "mp4_url": "", "mp4_headers": {}}
        crawler._download_media = lambda *_args, **_kwargs: {"ok": False, "error": "未捕获到媒体地址"}
        item = {"title": "回退标题", "author_name": "回退账号", "cover_url": "", "author_url": "https://example.test/author"}
        crawler._capture_one_media(object(), object(), item, 0, None)
        assert item["platform_video_id"].startswith("unknown_")
        assert item["media_capture"]["fallback_id"] is True
        assert item["_video_file"]["ok"] is False
        assert item["_cover_file"]["ok"] is False
    finally:
        module.settings = original
    crawler.cleanup_incoming()


def test_redact_removes_secret_values_from_log_details():
    cleaned = redact({"password": "plain-secret", "nested": {"token": "abc", "note": "visible"}})
    assert cleaned["password"] == "[redacted]"
    assert cleaned["nested"]["token"] == "[redacted]"
    assert cleaned["nested"]["note"] == "visible"


def test_response_listener_keeps_risk_signal_even_after_later_responses():
    crawler = TargetCrawler(RuntimeOptions(), job_id=909)
    crawler._on_response(SimpleNamespace(url="https://sucai-api.chanmama.com/v1/live/search", status=429, json=lambda: {}))
    assert crawler._risk_signal["status"] == 429
    crawler.search_responses.append({"status": 200, "code": 0, "msg": "success"})
    with pytest.raises(RiskControl):
        crawler._raise_if_login_or_risk(FakePage())
    crawler.cleanup_incoming()


def test_response_listener_flags_180027_as_risk_control():
    crawler = TargetCrawler(RuntimeOptions(), job_id=910)
    crawler._on_response(
        SimpleNamespace(
            url="https://sucai-api.chanmama.com/v1/live/search",
            status=200,
            json=lambda: {
                "code": 180027,
                "msg": "检测到当前操作包含批量或自动化读取产品数据的行为，请使用官方接口",
            },
        )
    )
    assert crawler._risk_signal is not None
    assert crawler._risk_signal["code"] == 180027
    assert crawler.search_responses[-1]["code"] == 180027

    # 风控后的正常响应不能把已有风控信号覆盖掉。
    crawler._on_response(
        SimpleNamespace(
            url="https://sucai-api.chanmama.com/v1/live/search",
            status=200,
            json=lambda: {"code": 0, "msg": "success"},
        )
    )
    with pytest.raises(RiskControl) as exc_info:
        crawler._raise_if_login_or_risk(FakePage())
    message = str(exc_info.value)
    assert "平台检测到自动化读取" in message
    assert "任务已停止" in message
    assert "未自动重试" in message
    assert "请人工确认" in message
    crawler.cleanup_incoming()


def test_automation_warning_message_without_180027_is_risk_control():
    crawler = TargetCrawler(RuntimeOptions(), job_id=911)
    crawler.search_responses = [
        {"status": 200, "code": 0, "msg": "检测到批量或自动化读取产品数据的行为，已限制访问"},
    ]
    with pytest.raises(RiskControl) as exc_info:
        crawler._raise_if_login_or_risk(FakePage())
    assert "未自动重试" in str(exc_info.value)
    crawler.cleanup_incoming()


def test_download_media_respects_cancel_event(tmp_path: Path):
    crawler = TargetCrawler(RuntimeOptions(), job_id=905)
    cancel_event = threading.Event()
    cancel_event.set()
    context = SimpleNamespace(request=FakeRequestContext([]))
    with pytest.raises(CrawlCancelled):
        crawler._download_media(context, url="https://cdn.example/video.mp4", headers={}, dest_base=tmp_path / "video", default_ext=".mp4", min_bytes=100, cancel_event=cancel_event)
    crawler.cleanup_incoming()


def test_chrome_executable_uses_configured_path(tmp_path: Path):
    fake = tmp_path / "chrome.exe"
    fake.write_bytes(b"MZ")
    monkey_settings = replace(settings, chrome_path=str(fake))
    import app.services.crawler as module

    original = module.settings
    module.settings = monkey_settings
    try:
        assert chrome_executable() == str(fake)
    finally:
        module.settings = original


def test_unsupported_filters_are_rejected_before_any_browser_action():
    crawler = TargetCrawler(RuntimeOptions(), job_id=906)
    with pytest.raises(UnsupportedFilter):
        crawler.apply_filters(object(), {"extra_filters": {"受众画像": {"gender": "女性居多"}}}, None)
    crawler.cleanup_incoming()


def test_crawl_manager_is_single_worker_and_cleans_temporary_incoming():
    assert crawl_manager.max_workers == 1
    crawler = TargetCrawler(RuntimeOptions(), job_id=907)
    assert crawler.incoming_dir.exists()
    crawler.cleanup_incoming()
    assert not crawler.incoming_dir.exists()


def test_parse_count_handles_operational_formats():
    assert parse_count("2,263") == 2263
    assert parse_count("60.7w") == 607000
    assert parse_count("16.9万") == 169000
    assert parse_count("-") == 0


@pytest.mark.skipif(chrome_executable() is None, reason="系统未安装 Chrome/Edge")
def test_card_parser_reads_local_rendered_cards():
    html = """
    <html><body>
      <div class="card-item">
        <div class="video-section">
          <div class="mask" style="background-image:url('https://example.test/cover1.webp')"></div>
          <div class="cover-video"><div class="img-lazy" data-src="https://example.test/cover1.webp"></div></div>
        </div>
        <div class="score-value">25</div>
        <div class="card-item-material">
          <div class="title">测试标题一</div>
          <div class="author-box">
            <a class="name" href="https://example.test/author/1">测试账号一</a>
            <div class="img-box" data-src="https://example.test/avatar1.jpg"></div>
            <div class="ml16">粉丝数: 1,234</div>
          </div>
          <div class="mt16"><span class="avenir-roman">3</span><span class="avenir-roman">12/22-12/24</span></div>
          <div class="mt8">
            <div class="interaction-box"><span class="avenir-roman">11</span></div>
            <div class="interaction-box"><span class="avenir-roman">5</span></div>
            <div class="interaction-box"><span class="avenir-roman">1</span></div>
          </div>
        </div>
      </div>
      <div class="card-item">
        <div class="video-section"><div class="cover-video"><div class="img-lazy" data-src="https://example.test/cover2.webp"></div></div></div>
        <div class="score-value">0</div>
        <div class="card-item-material">
          <div class="title">测试标题二</div>
          <div class="author-box"><a class="name" href="https://example.test/author/2">测试账号二</a><div class="ml16">粉丝数: 60.7w</div></div>
          <div class="mt16"><span class="avenir-roman">25</span><span class="avenir-roman">08/11-12/24</span></div>
          <div class="mt8">
            <div class="interaction-box"><span class="avenir-roman">49</span></div>
            <div class="interaction-box"><span class="avenir-roman">16</span></div>
            <div class="interaction-box"><span class="avenir-roman">9</span></div>
          </div>
        </div>
      </div>
      <div class="el-pagination__total">共 4800 条</div>
    </body></html>
    """
    from playwright.sync_api import sync_playwright

    playwright = sync_playwright().start()
    browser = None
    try:
        browser = playwright.chromium.launch(executable_path=chrome_executable(), headless=True)
        page = browser.new_page()
        page.set_content(html)
        data = page.evaluate(EXTRACT_CARDS_JS, 2)
        assert data["total_text"] == "共 4800 条"
        assert len(data["items"]) == 2
        first = data["items"][0]
        assert first["title"] == "测试标题一"
        assert first["author_name"] == "测试账号一"
        assert first["author_url"] == "https://example.test/author/1"
        assert first["followers_text"] == "粉丝数: 1,234"
        assert first["run_score_text"] == "25"
        assert first["delivery_days_text"] == "3"
        assert first["delivery_period"] == "12/22-12/24"
        assert first["interaction_values"] == ["11", "5", "1"]
        assert first["cover_url"] == "https://example.test/cover1.webp"
        assert data["items"][1]["followers_text"] == "粉丝数: 60.7w"
    finally:
        if browser:
            browser.close()
        playwright.stop()

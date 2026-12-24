from __future__ import annotations

import json
from pathlib import Path

from app.config import settings
from app.services.crawler import RuntimeOptions, TargetCrawler


class FakeNode:
    def __init__(self, page, selector=""):
        self.page = page
        self.selector = selector

    def click(self, **_kwargs):
        self.page.clicks.append(self.selector)

    def get_by_text(self, _text, exact=False):
        return self

    def locator(self, _selector):
        return self


class FakeOptions:
    def count(self):
        return 1

    def nth(self, _index):
        return self

    def inner_text(self, timeout=None):
        return "不限"


class FakePopover:
    def locator(self, _selector):
        return FakeOptions()


class FakeKeyboard:
    def __init__(self, page):
        self.page = page

    def press(self, key):
        self.page.keys.append(key)


class FakePage:
    def __init__(self):
        self.clicks: list[str] = []
        self.keys: list[str] = []
        self.keyboard = FakeKeyboard(self)

    def goto(self, _url, **_kwargs):
        return None

    def wait_for_timeout(self, _ms):
        return None

    def wait_for_selector(self, _selector, timeout=None):
        return None

    def evaluate(self, _script, *_args):
        return {
            "search_types": ["按综合搜"],
            "hot_tags": ["新发素材"],
            "grouped": {
                "品类筛选": ["全部", "结构测试品类"],
                "素材形式": ["全部"],
                "抖音号类型": ["品牌自营号"],
                "完播情况": ["5秒完播率", "完播率"],
            },
            "date_ranges": ["近7天"],
            "sort_options": [{"field": "投放时间", "subs": []}],
        }

    def locator(self, selector: str):
        return FakeNode(self, selector)


class FakeContext:
    def __init__(self, page):
        self.page = page

    def new_page(self):
        return self.page

    def storage_state(self, path=None):
        if path:
            Path(path).write_text(json.dumps({"cookies": [], "origins": []}), encoding="utf-8")


class FakeBrowser:
    def __init__(self, context):
        self.context = context
        self.closed = False

    def new_context(self, **_kwargs):
        return self.context

    def close(self):
        self.closed = True


class FakePlaywright:
    def __init__(self, browser):
        self.browser = browser
        self.stopped = False

    def stop(self):
        self.stopped = True


def test_probe_schema_reads_live_structure_and_saves_session(monkeypatch):
    settings.target_state_path.parent.mkdir(parents=True, exist_ok=True)
    settings.target_state_path.write_text('{}', encoding='utf-8')
    crawler = TargetCrawler(RuntimeOptions(), job_id=1101)
    page = FakePage()
    context = FakeContext(page)
    browser = FakeBrowser(context)
    playwright = FakePlaywright(browser)

    monkeypatch.setattr(crawler, "_launch", lambda headless=True: (playwright, browser))
    monkeypatch.setattr(crawler, "_new_context", lambda _browser, storage_state=None: context)
    monkeypatch.setattr(crawler, "_open_crawl_page", lambda _context: page)
    monkeypatch.setattr(crawler, "_raise_if_login_or_risk", lambda _page: None)
    monkeypatch.setattr(crawler, "_visible", lambda locator: locator)
    monkeypatch.setattr(crawler, "_visible_popover", lambda _page: FakePopover())

    result = crawler.probe_schema()

    assert result["categories"] == ["全部", "结构测试品类"]
    assert result["search_types"] == ["按综合搜"]
    assert result["version"]
    assert any(item["label"] == "跑量分" and item["supported"] for item in result["popover_filters"])
    assert any(item["label"] == "受众画像" and not item["supported"] for item in result["popover_filters"])
    assert settings.target_state_path.exists()
    assert browser.closed and playwright.stopped
    assert page.keys.count("Escape") >= 1
    crawler.cleanup_incoming()

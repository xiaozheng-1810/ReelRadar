from __future__ import annotations

import pytest

from app.services.crawler import RuntimeOptions, TargetCrawler, UnsupportedFilter


class FakeNode:
    def __init__(self, selector: str = "", text: str = ""):
        self.selector = selector
        self.text = text
        self.clicks = 0
        self.fills: list[str] = []

    def click(self, **_kwargs):
        self.clicks += 1

    def fill(self, value):
        self.fills.append(value)

    def inner_text(self, timeout=None):
        return self.text

    def count(self):
        return 1

    def nth(self, _index):
        return self

    def locator(self, selector):
        return self

    def get_by_text(self, _text, exact=False):
        return self

    @property
    def first(self):
        return self

    def is_visible(self):
        return True


class FakeKeyboard:
    def __init__(self, page):
        self.page = page

    def press(self, key):
        self.page.key_presses.append(key)


class FakePage:
    def __init__(self):
        self.locators: list[str] = []
        self.key_presses: list[str] = []
        self.keyboard = FakeKeyboard(self)

    def locator(self, selector: str):
        self.locators.append(selector)
        return FakeNode(selector, "跑量分")

    def wait_for_timeout(self, _ms):
        return None


def _crawler(job_id: int) -> TargetCrawler:
    return TargetCrawler(RuntimeOptions(), job_id=job_id)


def test_apply_filters_orchestrates_keyword_category_date_sort_and_popover(monkeypatch):
    crawler = _crawler(1001)
    page = FakePage()
    clicked: list[tuple[str, str]] = []
    popovers: list[tuple[str, list[str]]] = []
    waited: list[int] = []
    monkeypatch.setattr(crawler, "_visible", lambda locator: locator)
    monkeypatch.setattr(crawler, "_filter_box", lambda _page, label: label)
    monkeypatch.setattr(crawler, "_click_filter_option", lambda _page, box, text, _event: clicked.append((box, text)))
    monkeypatch.setattr(crawler, "_apply_popover_filter", lambda _page, label, values, _event: popovers.append((label, values)))
    monkeypatch.setattr(crawler, "_wait_search_update", lambda _page, previous, _event, timeout_ms=30000: waited.append(previous) or True)
    monkeypatch.setattr(crawler, "_filter_pause", lambda _page, _event: None)
    monkeypatch.setattr(crawler, "_sleep", lambda _page, _seconds, _event, _reason="": None)
    monkeypatch.setattr(crawler, "_raise_if_login_or_risk", lambda _page: None)

    filters = {
        "keyword": "冰箱",
        "search_type": "按综合搜",
        "category": "食品饮料",
        "date_range": "近7天",
        "sort": {"field": "跑量分"},
        "popover_filters": [{"label": "跑量分", "values": [">80"]}],
    }
    crawler.apply_filters(page, filters, None)

    assert ("品类筛选", "食品饮料") in clicked
    assert ("跑量分", [">80"]) in popovers
    assert page.key_presses == ["Enter"]
    assert any("input[placeholder*=\"关键词\"]" in selector for selector in page.locators)
    assert any(".date-select .el-radio-button__inner" in selector for selector in page.locators)
    assert any(".material-sort .item" in selector for selector in page.locators)
    assert waited
    crawler.cleanup_incoming()


def test_apply_filters_orchestrates_category_account_and_run_score(monkeypatch):
    crawler = _crawler(1002)
    page = FakePage()
    clicked: list[tuple[str, str]] = []
    popovers: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(crawler, "_visible", lambda locator: locator)
    monkeypatch.setattr(crawler, "_filter_box", lambda _page, label: label)
    monkeypatch.setattr(crawler, "_click_filter_option", lambda _page, box, text, _event: clicked.append((box, text)))
    monkeypatch.setattr(crawler, "_apply_popover_filter", lambda _page, label, values, _event: popovers.append((label, values)))
    monkeypatch.setattr(crawler, "_wait_search_update", lambda _page, _previous, _event, timeout_ms=30000: True)
    monkeypatch.setattr(crawler, "_filter_pause", lambda _page, _event: None)
    monkeypatch.setattr(crawler, "_sleep", lambda _page, _seconds, _event, _reason="": None)

    crawler.apply_filters(page, {"category": "食品饮料", "account_types": ["达人号"], "popover_filters": [{"label": "跑量分", "values": [">80"]}]}, None)
    assert clicked == [("品类筛选", "食品饮料"), ("抖音号类型", "达人号")]
    assert popovers == [("跑量分", [">80"])]
    crawler.cleanup_incoming()


class FakeWord:
    def count(self):
        return 0


class FakeOption:
    def __init__(self, text: str, clicked: list[str]):
        self.text = text
        self.clicked = clicked

    def inner_text(self, timeout=None):
        return self.text

    def locator(self, _selector):
        return FakeWord()

    def click(self):
        self.clicked.append(self.text)


class FakeOptions:
    def __init__(self, clicked: list[str]):
        self.clicked = clicked

    def count(self):
        return 2

    def nth(self, index):
        return FakeOption(">80" if index == 0 else "<30", self.clicked)


class FakePopover:
    def __init__(self, clicked: list[str]):
        self.clicked = clicked
        self.confirm_clicked = 0

    def locator(self, _selector):
        return FakeOptions(self.clicked)

    def get_by_text(self, _text, exact=False):
        return self


def test_apply_popover_filter_selects_values_and_confirms(monkeypatch):
    crawler = _crawler(1003)
    page = FakePage()
    clicked: list[str] = []
    pop = FakePopover(clicked)
    label_node = FakeNode(".search-menu", "跑量分")
    confirm_node = FakeNode("确定", "确定")
    nodes = iter([label_node, confirm_node])
    monkeypatch.setattr(crawler, "_visible", lambda _locator: next(nodes))
    monkeypatch.setattr(crawler, "_visible_popover", lambda _page: pop)
    monkeypatch.setattr(crawler, "_wait_search_update", lambda _page, _previous, _event, timeout_ms=12000: True)
    monkeypatch.setattr(crawler, "_filter_pause", lambda _page, _event: None)

    crawler._apply_popover_filter(page, "跑量分", [">80", "<30"], None)
    assert clicked == [">80", "<30"]
    assert confirm_node.clicks == 1
    crawler.cleanup_incoming()


def test_apply_popover_filter_rejects_unsupported_and_missing_options(monkeypatch):
    crawler = _crawler(1004)
    with pytest.raises(UnsupportedFilter):
        crawler._apply_popover_filter(FakePage(), "受众画像", ["女性居多"], None)

    pop = FakePopover([])
    nodes = iter([FakeNode(".search-menu", "跑量分"), FakeNode("确定", "确定")])
    monkeypatch.setattr(crawler, "_visible", lambda _locator: next(nodes))
    monkeypatch.setattr(crawler, "_visible_popover", lambda _page: pop)
    with pytest.raises(UnsupportedFilter):
        crawler._apply_popover_filter(FakePage(), "跑量分", [">999"], None)
    crawler.cleanup_incoming()

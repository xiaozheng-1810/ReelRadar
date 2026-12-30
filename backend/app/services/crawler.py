from __future__ import annotations

import json
import os
import random
import re
import shutil
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from ..config import mock_crawl_enabled, settings
from ..utils import canonical_json, iso_utc, parse_count, sha256_bytes, sha256_text, utcnow
from .filters import POPOVER_FILTERS


class CrawlError(Exception):
    code = "CRAWL_FAILED"

    def __init__(self, message: str, *, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class CrawlCancelled(CrawlError):
    code = "CANCELLED"

    def __init__(self):
        super().__init__("任务已由用户取消")


class TargetLoginRequired(CrawlError):
    code = "TARGET_LOGIN_REQUIRED"

    def __init__(self, message: str = "目标站点登录已失效，请到「系统设置」重新登录蝉妈妈"):
        super().__init__(message)


class RiskControl(CrawlError):
    code = "RISK_CONTROL"


class UnsupportedFilter(CrawlError):
    code = "UNSUPPORTED_FILTER"


class PageStructureChanged(CrawlError):
    code = "PAGE_STRUCTURE_CHANGED"


AUTOMATION_RISK_CODE = 180027
AUTOMATION_RISK_MARKERS = ("自动化读取", "批量读取", "批量或自动化", "批量/自动化", "数据抓取行为")


def _is_automation_risk(code: Any, message: str) -> bool:
    if code == AUTOMATION_RISK_CODE:
        return True
    return any(marker in (message or "") for marker in AUTOMATION_RISK_MARKERS)


@dataclass
class RuntimeOptions:
    top_n: int = 10
    min_delay_seconds: float = 5.0
    max_delay_seconds: float = 12.0
    download_video: bool = True
    download_cover: bool = True


EXTRACT_CARDS_JS = r"""
(limit) => {
  const getBackgroundUrl = (el) => {
    if (!el) return '';
    const style = getComputedStyle(el);
    const bg = style.backgroundImage || '';
    const match = bg.match(/url\(["']?(.*?)["']?\)/);
    return match ? match[1] : '';
  };
  const absolute = (value) => {
    try { return new URL(value, location.href).href; } catch (_) { return value || ''; }
  };
  const cards = Array.from(document.querySelectorAll('.card-item')).slice(0, limit);
  const items = cards.map((el, index) => {
    const text = (selector) => {
      const node = el.querySelector(selector);
      return node ? (node.innerText || node.textContent || '').trim() : '';
    };
    const texts = (selector) => Array.from(el.querySelectorAll(selector))
      .filter((node) => {
        const r = node.getBoundingClientRect();
        return r.width > 0 && r.height > 0;
      })
      .map((node) => (node.innerText || node.textContent || '').trim())
      .filter(Boolean);
    const coverEl = el.querySelector('.cover-video .img-lazy') || el.querySelector('.video-section .img-lazy');
    const maskEl = el.querySelector('.mask');
    const cover = (coverEl && (coverEl.getAttribute('data-src') || getBackgroundUrl(coverEl))) || getBackgroundUrl(maskEl);
    const authorLink = el.querySelector('.author-box a.name') || el.querySelector('.author-box a[href]');
    const avatarEl = el.querySelector('.author-box .img-box') || el.querySelector('.author-box .img-lazy');
    const avatar = avatarEl ? (avatarEl.getAttribute('data-src') || getBackgroundUrl(avatarEl)) : '';
    const deliveryValues = texts('.mt16 .avenir-roman');
    const interactionValues = texts('.mt8 .interaction-box .avenir-roman');
    const followersNode = el.querySelector('.author-box .ml16');
    return {
      rank: index + 1,
      title: text('.card-item-material .title') || text('.title'),
      author_name: text('.author-box a.name') || text('.author-box .name'),
      author_url: absolute(authorLink ? authorLink.getAttribute('href') : ''),
      author_avatar_url: absolute(avatar),
      followers_text: followersNode ? (followersNode.innerText || followersNode.textContent || '').trim() : '',
      run_score_text: text('.score-value'),
      delivery_days_text: deliveryValues[0] || '',
      delivery_period: deliveryValues[1] || '',
      interaction_values: interactionValues,
      cover_url: absolute(cover),
      card_text: (el.innerText || '').trim().slice(0, 1200),
      is_favorited: !!el.querySelector('.fav-section.is-active, .fav-icon.is-active'),
    };
  });
  const totalNode = document.querySelector('.el-pagination__total');
  return {
    items,
    total_text: totalNode ? (totalNode.innerText || totalNode.textContent || '').trim() : '',
    captured_at: new Date().toISOString(),
  };
}
"""


def chrome_executable() -> str | None:
    if settings.chrome_path and Path(settings.chrome_path).exists():
        return settings.chrome_path
    return None


def _safe_headers(headers: dict[str, str]) -> dict[str, str]:
    blocked = {"host", "connection", "content-length", "cookie", "authorization"}
    cleaned: dict[str, str] = {}
    for key, value in headers.items():
        key_text = str(key)
        # HTTP/2 pseudo-headers (:authority, :method, :path, :scheme) are not
        # valid in Playwright's APIRequestContext and must never be replayed.
        if key_text.startswith(":") or key_text.lower() in blocked:
            continue
        cleaned[key_text] = str(value)
    return cleaned


def _set_header(headers: dict[str, str], name: str, value: str) -> None:
    """Set one header case-insensitively, avoiding duplicate Range/Referer keys."""
    for key in list(headers):
        if key.lower() == name.lower():
            headers.pop(key, None)
    headers[name] = value


def _mime_extension(mime: str, default_ext: str) -> str:
    mime = (mime or "").lower().split(";")[0].strip()
    mapping = {
        "video/mp4": ".mp4",
        "video/webm": ".webm",
        "image/webp": ".webp",
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/gif": ".gif",
    }
    return mapping.get(mime, default_ext)


class TargetCrawler:
    def __init__(self, options: RuntimeOptions, job_id: int, logger: Callable[..., None] | None = None):
        self.options = RuntimeOptions(**vars(options))
        self.options.min_delay_seconds = max(5.0, float(self.options.min_delay_seconds))
        self.options.max_delay_seconds = max(self.options.min_delay_seconds, float(self.options.max_delay_seconds))
        self.options.top_n = max(1, min(10, int(self.options.top_n)))
        self.job_id = job_id
        self.logger = logger or (lambda *_args, **_kwargs: None)
        self.incoming_dir = settings.incoming_dir / f"job_{job_id}_{uuid.uuid4().hex[:8]}"
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        self.search_responses: list[dict[str, Any]] = []
        self._capture_media = False
        self._media_state: dict[str, Any] = {}
        self._risk_signal: dict[str, Any] | None = None
        self._login_signal: dict[str, Any] | None = None

    def _log(self, level: str, message: str, **details: Any) -> None:
        try:
            self.logger(level, message, details)
        except Exception:
            pass

    def _sleep(self, page, seconds: float, cancel_event: threading.Event | None, reason: str = "") -> None:
        if reason:
            self._log("info", f"{reason}，拟人等待 {seconds:.1f} 秒")
        deadline = time.monotonic() + max(0.0, seconds)
        while time.monotonic() < deadline:
            if cancel_event and cancel_event.is_set():
                raise CrawlCancelled()
            page.wait_for_timeout(min(300, max(20, int((deadline - time.monotonic()) * 1000))))

    def _human_pause(self, page, cancel_event: threading.Event | None, reason: str, scale: float = 1.0) -> None:
        low = max(1.0, self.options.min_delay_seconds * scale)
        high = max(low, self.options.max_delay_seconds * scale)
        self._sleep(page, random.uniform(low, high), cancel_event, reason)

    def _filter_pause(self, page, cancel_event: threading.Event | None) -> None:
        low = max(1.6, self.options.min_delay_seconds * 0.4)
        high = max(low + 0.4, self.options.min_delay_seconds * 0.72)
        self._sleep(page, random.uniform(low, high), cancel_event)

    def _launch(self, *, headless: bool = True):
        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:
            raise CrawlError("浏览器自动化组件未安装，请先执行 pip install -r backend/requirements.txt") from exc
        playwright = sync_playwright().start()
        launch_kwargs: dict[str, Any] = {
            "headless": headless,
            "args": ["--no-first-run", "--no-default-browser-check", "--disable-blink-features=AutomationControlled"],
        }
        executable = chrome_executable()
        if executable:
            launch_kwargs["executable_path"] = executable
        try:
            browser = playwright.chromium.launch(**launch_kwargs)
        except Exception as exc:
            playwright.stop()
            raise CrawlError("未找到可用浏览器。请安装 Chrome/Edge，或设置 CMM_CHROME_PATH 后重试。", details={"browser_error": str(exc)[:400]}) from exc
        return playwright, browser

    def _new_context(self, browser, *, storage_state: str | None = None):
        ctx_kwargs: dict[str, Any] = {"viewport": {"width": 1440, "height": 1080}, "locale": "zh-CN", "timezone_id": "Asia/Shanghai"}
        state_path = Path(storage_state) if storage_state else (settings.target_state_path if settings.target_state_path.exists() else None)
        if state_path and Path(state_path).exists():
            ctx_kwargs["storage_state"] = str(state_path)
        context = browser.new_context(**ctx_kwargs)
        context.set_default_timeout(18000)
        context.set_default_navigation_timeout(60000)
        return context

    def _open_crawl_page(self, context):
        page = context.new_page()
        page.on("response", self._on_response)
        page.on("request", self._on_request)
        return page

    def _on_response(self, response) -> None:
        try:
            url = response.url
        except Exception:
            return
        if "/v1/live/search" not in url:
            return
        record: dict[str, Any] = {"status": response.status, "code": None, "msg": "", "url": url}
        try:
            payload = response.json()
            if isinstance(payload, dict):
                record["code"] = payload.get("code")
                record["msg"] = str(payload.get("msg") or "")
        except Exception:
            pass
        self.search_responses.append(record)
        if record.get("status") in (403, 429):
            self._risk_signal = {"status": record.get("status"), "url": url}
        elif _is_automation_risk(record.get("code"), record.get("msg", "")):
            # 平台返回 HTTP 200 但业务码 180027 / 自动化读取警告，同样属于风控，必须立即停止。
            self._risk_signal = {
                "status": record.get("status"),
                "code": record.get("code"),
                "msg": str(record.get("msg") or "")[:200],
                "url": url,
                "reason": "automation_risk",
            }
        if record.get("code") == 180200 or "权限不足" in record.get("msg", ""):
            self._login_signal = {"code": record.get("code"), "msg": record.get("msg", "")}

    def _on_request(self, request) -> None:
        if not self._capture_media:
            return
        try:
            url = request.url
        except Exception:
            return
        try:
            if "open.douyin.com/player/video" in url:
                vid = (parse_qs(urlparse(url).query).get("vid") or [""])[0]
                if vid:
                    self._media_state["aweme_id"] = vid
                    self._media_state["aweme_source"] = "embed_player"
            if "/embed/video/check" in url:
                vid = self._extract_video_id(url, getattr(request, "post_data", "") or "")
                if vid:
                    self._media_state["aweme_id"] = vid
                    self._media_state.setdefault("aweme_source", "embed_check")
            if not self._media_state.get("aweme_id"):
                vid = self._extract_video_id(url, getattr(request, "post_data", "") or "")
                if vid:
                    self._media_state["aweme_id"] = vid
                    self._media_state.setdefault("aweme_source", "aweme_detail")
            lowered = url.lower()
            if ("mime_type=video_mp4" in lowered or ".mp4" in lowered or "douyinvod.com" in lowered) and request.resource_type in {"media", "xhr", "fetch"}:
                if not self._media_state.get("mp4_url"):
                    self._media_state["mp4_url"] = url
                    self._media_state["mp4_request"] = request
                    self._media_state["mp4_headers"] = _safe_headers(dict(getattr(request, "headers", {}) or {}))
        except Exception:
            return

    @staticmethod
    def _extract_video_id(url: str, post_data: str = "") -> str:
        for source in (url, post_data or ""):
            match = re.search(r"(?:aweme_id|vid|item_id|video_id)[=/%3D:]+(\d{8,})", source, re.IGNORECASE)
            if match:
                return match.group(1)
        return ""

    def _close(self, playwright, browser) -> None:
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

    def _raise_if_login_or_risk(self, page) -> None:
        if self._risk_signal:
            if self._risk_signal.get("reason") == "automation_risk" or _is_automation_risk(
                self._risk_signal.get("code"), self._risk_signal.get("msg", "")
            ):
                raise RiskControl(
                    "平台检测到自动化读取，任务已停止，未自动重试，请人工确认",
                    details=dict(self._risk_signal),
                )
            raise RiskControl(f"目标站点返回 HTTP {self._risk_signal.get('status')}，已停止抓取以保护账号。", details=dict(self._risk_signal))
        if self._login_signal:
            raise TargetLoginRequired()
        try:
            current_url = page.url or ""
        except Exception:
            current_url = ""
        if "/login" in current_url:
            raise TargetLoginRequired()
        try:
            body_text = page.locator("body").inner_text(timeout=2500)
        except Exception:
            body_text = ""
        if "密码登录" in body_text and "请输入11位手机号" in body_text:
            raise TargetLoginRequired()
        for marker in ("访问过于频繁", "操作频繁", "请完成验证", "滑块验证", "安全验证", "账号存在风险", "验证码校验"):
            if marker in body_text:
                raise RiskControl(f"目标站点触发风控提示：{marker}。任务已停止，未继续请求。", details={"marker": marker})
        for response in self.search_responses[-5:]:
            status = response.get("status")
            if status in (403, 429):
                raise RiskControl(f"目标站点返回 HTTP {status}，已停止抓取以保护账号。", details={"status": status})
            code = response.get("code")
            message = response.get("msg") or ""
            if code == 180200 or "权限不足" in message:
                raise TargetLoginRequired()
            if _is_automation_risk(code, message):
                raise RiskControl(
                    "平台检测到自动化读取，任务已停止，未自动重试，请人工确认",
                    details={"code": code, "msg": message[:200], "status": status, "reason": "automation_risk"},
                )
            if code not in (None, 0) and ("频繁" in message or "验证" in message or "风控" in message):
                raise RiskControl(f"目标站点提示：{message}", details={"code": code})

    def _wait_search_update(self, page, previous_count: int, cancel_event: threading.Event | None, timeout_ms: int = 30000) -> bool:
        elapsed = 0
        while elapsed < timeout_ms:
            if cancel_event and cancel_event.is_set():
                raise CrawlCancelled()
            if len(self.search_responses) > previous_count:
                self._sleep(page, 1.0, cancel_event)
                self._raise_if_login_or_risk(page)
                return True
            page.wait_for_timeout(250)
            elapsed += 250
        self._raise_if_login_or_risk(page)
        return False

    def _navigate_target(self, page, cancel_event: threading.Event | None) -> None:
        self._log("info", "打开目标筛选页面")
        page.goto(settings.target_url, wait_until="domcontentloaded", timeout=60000)
        low = max(3.0, self.options.min_delay_seconds * 0.6)
        high = min(9.0, self.options.max_delay_seconds * 0.8)
        self._sleep(page, random.uniform(low, max(low, high)), cancel_event)
        self._raise_if_login_or_risk(page)
        try:
            page.wait_for_selector(".card-item", timeout=25000)
        except Exception:
            self._raise_if_login_or_risk(page)
            raise PageStructureChanged("未发现素材卡片。目标页面可能已改版，或当前筛选没有结果。")
        self._raise_if_login_or_risk(page)

    @staticmethod
    def _visible(locator):
        try:
            count = locator.count()
        except Exception:
            return None
        for idx in range(min(count, 40)):
            candidate = locator.nth(idx)
            try:
                if candidate.is_visible():
                    return candidate
            except Exception:
                continue
        return None

    def _exact_visible_in(self, container, text: str):
        candidate = self._visible(container.get_by_text(text, exact=True))
        if candidate:
            return candidate
        escaped = re.escape(text)
        return self._visible(container.locator(".item, .condition-item, .select-item, .check-group-common, .el-checkbox, .el-radio-button__inner").filter(has_text=re.compile(rf"^\s*{escaped}\s*$")))

    def _filter_box(self, page, label: str):
        boxes = page.locator(".search-menu .category-box")
        for idx in range(boxes.count()):
            box = boxes.nth(idx)
            try:
                box_label = box.locator("label.origin-tit").first.inner_text(timeout=1000).strip()
            except Exception:
                continue
            if label in box_label:
                return box
        return None

    def _ensure_more_open(self, page) -> None:
        trigger = self._visible(page.locator(".more-filter-trigger"))
        if trigger:
            try:
                trigger.click()
                page.wait_for_timeout(600)
            except Exception:
                pass

    def _visible_popover(self, page):
        selectors = [
            ".el-popover.common-search-select1-popover:not([aria-hidden='true'])",
            ".el-popover.common-search-multiple-select1-popover:not([aria-hidden='true'])",
            ".el-popover.multi-select-popover1:not([aria-hidden='true'])",
            ".el-popover.double-level-select-multiple-popover:not([aria-hidden='true'])",
        ]
        for selector in selectors:
            visible = self._visible(page.locator(selector))
            if visible:
                return visible
        visible = self._visible(page.locator(".el-popover:not(.el-tooltip__popper)"))
        if visible:
            try:
                if visible.locator(".select-content, .fan-image-search-popover, .double-level-select").count():
                    return visible
            except Exception:
                pass
        return None

    @staticmethod
    def _popover_option_label(option) -> str:
        try:
            return re.sub(r"\s+", " ", option.inner_text(timeout=1500)).strip()
        except Exception:
            return ""

    def probe_schema(self) -> dict[str, Any]:
        if mock_crawl_enabled():
            raise RiskControl("当前处于本地 Mock 演示模式，不会探测真实目标站或自动重试。关闭 Mock 模式并人工确认后再刷新结构感知。")
        playwright = browser = None
        try:
            playwright, browser = self._launch(headless=True)
            if not settings.target_state_path.exists():
                raise TargetLoginRequired()
            context = self._new_context(browser)
            page = self._open_crawl_page(context)
            self._capture_media = False
            page.goto(settings.target_url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(6500)
            self._raise_if_login_or_risk(page)
            page.wait_for_selector(".search-menu", timeout=20000)
            probe = page.evaluate(
                r"""
                () => {
                  const texts = (nodes) => Array.from(nodes).map(n => (n.innerText || '').trim()).filter(Boolean);
                  const clean = (list) => Array.from(new Set(list));
                  const searchTypes = texts(document.querySelectorAll('.search-box .type-item'));
                  const hot = clean(texts(document.querySelectorAll('.search-box .hot-box .condition-item, .search-box .hot-box .check-group-common')));
                  const boxes = Array.from(document.querySelectorAll('.search-menu .category-box'));
                  const grouped = {};
                  for (const box of boxes) {
                    const labelNode = box.querySelector('label.origin-tit');
                    if (!labelNode) continue;
                    const label = (labelNode.innerText || '').trim();
                    const lines = (box.innerText || '').split(/\n+/).map(s => s.trim()).filter(Boolean);
                    grouped[label] = lines.filter(line => line !== label);
                  }
                  const dates = texts(document.querySelectorAll('.date-select .el-radio-button__inner')).filter(t => t !== '-');
                  const sort = Array.from(document.querySelectorAll('.material-sort .item')).map(item => {
                    const field = (item.querySelector('.text')?.innerText || '').trim();
                    const subs = texts(item.querySelectorAll('.sort-popper-search .text-item'));
                    return field ? {field, subs} : null;
                  }).filter(Boolean);
                  return {search_types: clean(searchTypes), hot_tags: clean(hot), grouped, date_ranges: clean(dates), sort_options: sort};
                }
                """
            )
            grouped = probe.pop("grouped", {})
            probe["categories"] = grouped.get("品类筛选", [])
            probe["material_forms"] = grouped.get("素材形式", [])
            probe["account_types"] = grouped.get("抖音号类型", [])
            probe["completion_filters"] = grouped.get("完播情况", [])
            probe["hot_tags"] = [x for x in probe.get("hot_tags", []) if x and x != "受众画像"]

            more = self._visible(page.locator(".more-filter-trigger"))
            if more:
                more.click()
                page.wait_for_timeout(700)

            labels = [item["label"] for item in POPOVER_FILTERS]
            live_popovers: list[dict[str, Any]] = []
            for label in labels:
                loc = self._visible(page.locator(".search-menu").get_by_text(label, exact=True))
                if not loc:
                    live_popovers.append({"label": label, "supported": False, "reason": "页面未找到该筛选项，可能已下线或改版"})
                    continue
                try:
                    loc.click(timeout=4000)
                    page.wait_for_timeout(500)
                    pop = self._visible_popover(page)
                    if not pop:
                        live_popovers.append({"label": label, "supported": False, "reason": "点击后未发现可选项，需人工确认"})
                        page.keyboard.press("Escape")
                        continue
                    options: list[str] = []
                    option_nodes = pop.locator(".select-content .list .item, .select-content .select-item, .fan-image-search-popover .item, .double-level-select-multiple-popover .item")
                    for idx in range(min(option_nodes.count(), 60)):
                        txt = self._popover_option_label(option_nodes.nth(idx))
                        if txt and txt not in options and len(txt) <= 40:
                            options.append(txt)
                    kind = "multi" if pop.locator(".select-content .select-item, .el-checkbox").count() else "single"
                    if label in {"发现城市", "受众画像", "广告属性", "素材属性", "直播筛选"}:
                        live_popovers.append({"label": label, "type": "complex", "options": options, "supported": False, "reason": "页面结构已检测，但组合选择仍需人工确认"})
                    elif options:
                        live_popovers.append({"label": label, "type": kind, "options": options, "supported": True})
                    else:
                        live_popovers.append({"label": label, "supported": False, "reason": "未读取到稳定选项"})
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(250)
                except Exception as exc:
                    live_popovers.append({"label": label, "supported": False, "reason": f"探测失败：{str(exc)[:80]}"})
                    try:
                        page.keyboard.press("Escape")
                    except Exception:
                        pass
                page.wait_for_timeout(random.randint(450, 900))
            probe["popover_filters"] = live_popovers
            probe["version"] = utcnow().strftime("%Y.%m.%d-%H%M")
            settings.target_state_path.parent.mkdir(parents=True, exist_ok=True)
            context.storage_state(path=str(settings.target_state_path))
            return probe
        finally:
            self._close(playwright, browser)

    def _click_filter_option(self, page, box, text: str, cancel_event: threading.Event | None) -> None:
        before = len(self.search_responses)
        option = self._exact_visible_in(box, text)
        if not option:
            raise UnsupportedFilter(f"页面上未找到筛选项「{text}」，未继续执行该条件。")
        option.click()
        page.wait_for_timeout(450)
        pop = self._visible_popover(page)
        if pop and len(self.search_responses) == before:
            nested = self._exact_visible_in(pop, text)
            if nested and nested != option:
                nested.click()
                page.wait_for_timeout(250)
            confirm = self._visible(pop.get_by_text("确定", exact=True))
            if confirm:
                confirm.click()
        self._wait_search_update(page, before, cancel_event)
        self._filter_pause(page, cancel_event)

    def _apply_popover_filter(self, page, label: str, values: list[str], cancel_event: threading.Event | None) -> None:
        seed = next((item for item in POPOVER_FILTERS if item["label"] == label), None)
        if seed and not seed.get("supported", True):
            raise UnsupportedFilter(f"筛选项「{label}」当前待适配，不会静默忽略：{seed.get('reason', '')}")
        loc = self._visible(page.locator(".search-menu").get_by_text(label, exact=True))
        if not loc:
            self._ensure_more_open(page)
            page.wait_for_timeout(500)
            loc = self._visible(page.locator(".search-menu").get_by_text(label, exact=True))
        if not loc:
            raise UnsupportedFilter(f"页面结构中没有找到筛选项「{label}」，请刷新结构感知后再试。")
        before = len(self.search_responses)
        loc.click()
        page.wait_for_timeout(500)
        pop = self._visible_popover(page)
        if not pop:
            self._raise_if_login_or_risk(page)
            changed = self._wait_search_update(page, before, cancel_event, timeout_ms=5000)
            if not changed:
                raise UnsupportedFilter(f"筛选项「{label}」没有出现选项弹层，当前无法确认是否生效。")
            self._filter_pause(page, cancel_event)
            return
        actual_values = [v for v in values if v not in {"不限", "全部"}]
        if not actual_values and any(v in {"不限", "全部"} for v in values):
            actual_values = ["不限" if self._visible(pop.get_by_text("不限", exact=True)) else "全部"]
        option_nodes = pop.locator(".select-content .list .item, .select-content .select-item")
        clicked = 0
        for value in actual_values:
            matched = None
            for idx in range(min(option_nodes.count(), 80)):
                node = option_nodes.nth(idx)
                label_text = self._popover_option_label(node)
                word = ""
                try:
                    word_node = node.locator(".word1")
                    if word_node.count():
                        word = (word_node.first.inner_text() or "").strip()
                except Exception:
                    pass
                if label_text == value or word == value or label_text.startswith(value + "\n"):
                    matched = node
                    break
            if not matched:
                raise UnsupportedFilter(f"筛选项「{label}」中未找到选项「{value}」，请刷新结构感知。")
            matched.click()
            clicked += 1
            page.wait_for_timeout(180)
            if len(actual_values) > 1 and not self._visible_popover(page):
                break
        if not clicked:
            raise UnsupportedFilter(f"筛选项「{label}」未选择到有效选项。")
        pop = self._visible_popover(page)
        if pop:
            confirm = self._visible(pop.get_by_text("确定", exact=True))
            if confirm:
                confirm.click()
            else:
                page.keyboard.press("Escape")
                page.mouse.click(10, 10)
        changed = self._wait_search_update(page, before, cancel_event, timeout_ms=12000)
        if not changed:
            self._raise_if_login_or_risk(page)
        self._filter_pause(page, cancel_event)

    def apply_filters(self, page, filters: dict[str, Any], cancel_event: threading.Event | None) -> None:
        if filters.get("extra_filters"):
            unsupported = "、".join(filters["extra_filters"].keys())
            raise UnsupportedFilter(f"条件中包含待适配字段：{unsupported}。已停止执行，避免误抓。")
        keyword = str(filters.get("keyword") or "").strip()
        search_type = str(filters.get("search_type") or "").strip()
        if keyword:
            if search_type:
                st = self._visible(page.locator(".search-box .type-item").get_by_text(search_type, exact=True))
                if st:
                    st.click()
                    page.wait_for_timeout(300)
            input_box = self._visible(page.locator('.search-box input[placeholder*="关键词"]'))
            if not input_box:
                raise PageStructureChanged("未找到关键词输入框，目标页搜索区可能已改版。")
            input_box.fill(keyword)
            before_count = len(self.search_responses)
            page.keyboard.press("Enter")
            page.wait_for_timeout(500)
            if len(self.search_responses) == before_count:
                search_btn = self._visible(page.locator(".search-box").get_by_text("搜素材", exact=True))
                if search_btn:
                    search_btn.click()
            self._wait_search_update(page, before_count, cancel_event)
            self._filter_pause(page, cancel_event)

        for tag in filters.get("hot_tags", []) or []:
            box = self._filter_box(page, "热门筛选")
            if not box:
                raise PageStructureChanged("未找到热门筛选区域。")
            self._click_filter_option(page, box, tag, cancel_event)

        category = filters.get("category")
        if category:
            box = self._filter_box(page, "品类筛选")
            if not box:
                raise PageStructureChanged("未找到品类筛选区域。")
            if category != "全部":
                self._click_filter_option(page, box, category, cancel_event)

        material_form = filters.get("material_form")
        if material_form and material_form != "全部":
            box = self._filter_box(page, "素材形式")
            if not box:
                raise PageStructureChanged("未找到素材形式筛选区域。")
            self._click_filter_option(page, box, material_form, cancel_event)

        for account_type in filters.get("account_types", []) or []:
            box = self._filter_box(page, "抖音号类型")
            if not box:
                raise PageStructureChanged("未找到抖音号类型筛选区域。")
            self._click_filter_option(page, box, account_type, cancel_event)

        date_range = filters.get("date_range")
        if date_range and date_range != "近30天":
            option = self._visible(page.locator(".date-select .el-radio-button__inner").get_by_text(date_range, exact=True))
            if not option:
                raise UnsupportedFilter(f"未找到时间范围「{date_range}」。")
            before = len(self.search_responses)
            option.click()
            self._wait_search_update(page, before, cancel_event)
            self._filter_pause(page, cancel_event)

        sort = filters.get("sort") or {}
        sort_field = sort.get("field") if isinstance(sort, dict) else ""
        sort_sub = sort.get("sub") if isinstance(sort, dict) else ""
        if sort_field and sort_field != "投放时间":
            sort_items = page.locator(".material-sort .item")
            target_item = None
            for idx in range(sort_items.count()):
                item = sort_items.nth(idx)
                try:
                    field_text = item.locator(".text").first.inner_text(timeout=1000).strip()
                except Exception:
                    continue
                if field_text == sort_field:
                    target_item = item
                    break
            if not target_item:
                raise UnsupportedFilter(f"未找到排序字段「{sort_field}」。")
            before = len(self.search_responses)
            target_item.locator(".text").first.click()
            page.wait_for_timeout(500)
            if sort_sub:
                pop = self._visible(page.locator(".sort-popper-search"))
                sub = self._visible(pop.get_by_text(sort_sub, exact=True)) if pop else None
                if not sub:
                    raise UnsupportedFilter(f"排序「{sort_field}」下未找到子项「{sort_sub}」。")
                sub.click()
            self._wait_search_update(page, before, cancel_event)
            self._filter_pause(page, cancel_event)

        for popover in filters.get("popover_filters", []) or []:
            label = popover.get("label")
            values = popover.get("values") or []
            if label and values:
                self._apply_popover_filter(page, label, values, cancel_event)
        self._sleep(page, random.uniform(1.2, 2.2), cancel_event)

    def _extract_cards(self, page) -> dict[str, Any]:
        self._raise_if_login_or_risk(page)
        data = page.evaluate(EXTRACT_CARDS_JS, self.options.top_n)
        if not data.get("items"):
            raise PageStructureChanged("筛选后没有读到素材卡片。可能是无结果、页面改版或登录失效。")
        total_text = data.get("total_text") or ""
        numbers = re.findall(r"[\d,]+", total_text)
        total_results = parse_count(numbers[0]) if numbers else len(data["items"])
        return {"items": data["items"], "total_results": total_results, "total_text": total_text}

    def _reset_media_capture(self) -> None:
        self._media_state = {"aweme_id": "", "mp4_url": "", "mp4_request": None, "mp4_headers": {}}
        self._capture_media = True

    def _capture_media_for_card(self, page, index: int, cancel_event: threading.Event | None) -> dict[str, Any]:
        self._reset_media_capture()
        cards = page.locator(".card-item")
        if cards.count() <= index:
            raise PageStructureChanged(f"第 {index + 1} 条素材卡片在页面上不存在，可能页面已重排。")
        card = cards.nth(index)
        try:
            card.scroll_into_view_if_needed(timeout=5000)
        except Exception:
            pass
        cover = card.locator(".cover-video")
        try:
            cover.click(timeout=6000)
        except Exception:
            box = card.bounding_box()
            if not box:
                raise PageStructureChanged(f"第 {index + 1} 条素材卡片不可点击。")
            page.mouse.click(box["x"] + box["width"] * 0.55, box["y"] + box["height"] * 0.28)

        elapsed = 0
        while elapsed < 22000:
            if cancel_event and cancel_event.is_set():
                raise CrawlCancelled()
            self._raise_if_login_or_risk(page)
            state = self._media_state
            ready = bool(state.get("aweme_id") or state.get("mp4_url"))
            if ready and (state.get("mp4_url") or not self.options.download_video):
                break
            page.wait_for_timeout(250)
            elapsed += 250
        self._capture_media = False
        state = self._media_state
        request_obj = state.get("mp4_request")
        headers = dict(state.get("mp4_headers") or {})
        if request_obj is not None:
            try:
                headers = _safe_headers(dict(request_obj.all_headers()))
            except Exception:
                pass
        return {
            "aweme_id": state.get("aweme_id") or "",
            "aweme_source": state.get("aweme_source") or "",
            "mp4_url": state.get("mp4_url") or "",
            "mp4_headers": headers,
        }

    def _download_media(self, context, *, url: str, headers: dict[str, str], dest_base: Path, default_ext: str, min_bytes: int, cancel_event: threading.Event | None) -> dict[str, Any]:
        if not url:
            return {"ok": False, "error": "未获取到媒体地址"}
        headers = _safe_headers(headers)
        first_headers = dict(headers)
        if not any(key.lower() == "accept" for key in first_headers):
            _set_header(first_headers, "Accept", "*/*")
        if not any(key.lower() == "referer" for key in first_headers):
            _set_header(first_headers, "Referer", settings.target_url)
        # Some CDN endpoints reject an open-ended Range ("bytes=0-") when replayed
        # through Playwright's APIRequestContext. Use bounded chunks and follow
        # Content-Range until the complete file is assembled.
        is_video = default_ext.lower() in {".mp4", ".webm"}
        chunk_size = 2 * 1024 * 1024
        if is_video:
            _set_header(first_headers, "Range", f"bytes=0-{chunk_size - 1}")
        parts: list[bytes] = []
        mime = ""
        current_headers = first_headers
        try:
            for _ in range(200):
                if cancel_event and cancel_event.is_set():
                    raise CrawlCancelled()
                response = context.request.get(url, headers=current_headers, timeout=180000)
                status = response.status
                if status not in (200, 206):
                    return {"ok": False, "status": status, "error": f"媒体下载返回 HTTP {status}"}
                try:
                    mime = response.headers.get("content-type", mime) or mime
                except Exception:
                    pass
                chunk = response.body()
                if not chunk:
                    break
                parts.append(chunk)
                range_header = response.headers.get("content-range", "")
                match = re.search(r"bytes\s+(\d+)-(\d+)/(\d+|\*)", range_header or "")
                if match:
                    end = int(match.group(2))
                    total_expected = int(match.group(3)) if match.group(3) != "*" else end + 1
                    if end + 1 >= total_expected:
                        break
                    next_start = end + 1
                    next_end = min(next_start + chunk_size - 1, total_expected - 1)
                    current_headers = dict(first_headers)
                    _set_header(current_headers, "Range", f"bytes={next_start}-{next_end}")
                else:
                    break
        except CrawlCancelled:
            raise
        except Exception as exc:
            return {"ok": False, "error": f"媒体下载失败：{str(exc)[:300]}"}
        body = b"".join(parts)
        if len(body) < min_bytes:
            return {"ok": False, "error": f"媒体文件过小（{len(body)} 字节），可能不是有效文件", "size": len(body)}
        if default_ext.lower() in {".mp4", ".webm"}:
            if b"ftyp" not in body[:128] and b"\x1aE\xdf\xa3" not in body[:64]:
                return {"ok": False, "error": "下载内容缺少有效视频文件头，可能被 CDN 风控页或错误页替代", "size": len(body)}
        ext = _mime_extension(mime, default_ext)
        dest = dest_base.with_suffix(ext)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        return {"ok": True, "path": str(dest), "size_bytes": len(body), "sha256": sha256_bytes(body), "mime_type": (mime or "").split(";")[0].strip(), "ext": ext}

    def _capture_one_media(self, context, page, item: dict[str, Any], index: int, cancel_event: threading.Event | None) -> None:
        card_dir = self.incoming_dir / f"rank_{index + 1:02d}"
        card_dir.mkdir(parents=True, exist_ok=True)
        media = self._capture_media_for_card(page, index, cancel_event)
        aweme_id = media.get("aweme_id") or ""
        if not aweme_id and media.get("mp4_url"):
            aweme_id = self._extract_video_id(media["mp4_url"])
        fallback = f"unknown_{sha256_text(canonical_json({'title': item.get('title'), 'author': item.get('author_name')}))[:24]}"
        if not aweme_id:
            aweme_id = fallback
            self._log("warning", f"第 {index + 1} 条未捕获到平台视频 ID，已用内容指纹临时标识；请检查页面是否改版。")
        item["platform_video_id"] = aweme_id
        item["source_url"] = f"https://www.douyin.com/video/{aweme_id}" if not aweme_id.startswith("unknown_") else item.get("author_url", "")
        item["media_capture"] = {"aweme_source": media.get("aweme_source") or "fallback_fingerprint", "mp4_captured": bool(media.get("mp4_url")), "fallback_id": aweme_id.startswith("unknown_")}
        cover_url = item.get("cover_url") or ""
        if self.options.download_cover and cover_url:
            item["_cover_file"] = self._download_media(context, url=cover_url, headers={"Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8", "Referer": settings.target_url, "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}, dest_base=card_dir / "cover", default_ext=".webp", min_bytes=100, cancel_event=cancel_event)
        else:
            item["_cover_file"] = {"ok": False, "error": "未开启封面下载或未读取到封面地址"}
        if self.options.download_video and media.get("mp4_url"):
            item["_video_file"] = self._download_media(context, url=media["mp4_url"], headers=media.get("mp4_headers") or {}, dest_base=card_dir / "video", default_ext=".mp4", min_bytes=4096, cancel_event=cancel_event)
        elif self.options.download_video:
            item["_video_file"] = {"ok": False, "error": "点击卡片后未捕获到 MP4 媒体请求，页面播放器可能已改版"}
        else:
            item["_video_file"] = {"ok": False, "error": "已设置仅保存元数据与封面"}

    def _normalize_item(self, raw: dict[str, Any]) -> dict[str, Any]:
        score_text = re.sub(r"[^\d.]", "", str(raw.get("run_score_text") or ""))
        try:
            run_score = float(score_text) if score_text else 0.0
        except ValueError:
            run_score = 0.0
        interactions = raw.get("interaction_values") or []
        followers_text = raw.get("followers_text") or ""
        return {
            "rank": int(raw.get("rank") or 0),
            "platform": "douyin",
            "platform_video_id": raw.get("platform_video_id", ""),
            "title": (raw.get("title") or "").strip(),
            "author_name": (raw.get("author_name") or "").strip(),
            "author_url": raw.get("author_url") or "",
            "author_avatar_url": raw.get("author_avatar_url") or "",
            "followers_text": followers_text,
            "followers_value": parse_count(followers_text),
            "run_score": run_score,
            "delivery_days": parse_count(raw.get("delivery_days_text")),
            "delivery_period": (raw.get("delivery_period") or "").strip(),
            "like_count": parse_count(interactions[0]) if len(interactions) > 0 else 0,
            "comment_count": parse_count(interactions[1]) if len(interactions) > 1 else 0,
            "share_count": parse_count(interactions[2]) if len(interactions) > 2 else 0,
            "like_text": interactions[0] if len(interactions) > 0 else "",
            "comment_text": interactions[1] if len(interactions) > 1 else "",
            "share_text": interactions[2] if len(interactions) > 2 else "",
            "cover_url": raw.get("cover_url") or "",
            "source_url": raw.get("source_url") or "",
            "publish_date": "",
            "duration_seconds": 0,
            "raw": raw,
            "media_capture": raw.get("media_capture") or {},
            "_cover_file": raw.get("_cover_file") or {},
            "_video_file": raw.get("_video_file") or {},
        }

    def crawl(self, filters: dict[str, Any], *, cancel_event: threading.Event | None = None, progress_callback: Callable[[int, str], None] | None = None) -> dict[str, Any]:
        def progress(value: int, stage: str) -> None:
            if progress_callback:
                progress_callback(value, stage)
        if mock_crawl_enabled():
            return self._crawl_mock(filters, cancel_event=cancel_event, progress=progress)
        playwright = browser = None
        try:
            if not settings.target_state_path.exists():
                raise TargetLoginRequired("尚未登录蝉妈妈。请先在「系统设置」打开目标站点登录窗口。")
            progress(5, "启动受控浏览器")
            playwright, browser = self._launch(headless=True)
            context = self._new_context(browser)
            page = self._open_crawl_page(context)
            self._capture_media = False
            progress(12, "打开目标页面并检查登录状态")
            self._navigate_target(page, cancel_event)
            progress(22, "按条件设置页面筛选")
            self.apply_filters(page, filters, cancel_event)
            self._raise_if_login_or_risk(page)
            progress(36, "读取筛选后当前榜单前十条")
            extracted = self._extract_cards(page)
            raw_items = extracted["items"][: self.options.top_n]
            total_results = extracted["total_results"]
            self._log("info", f"已读取 {len(raw_items)} 条候选素材，筛选结果总数约 {total_results}")
            progress(45, "逐条切换播放并抓取视频文件")
            for index, raw in enumerate(raw_items):
                if cancel_event and cancel_event.is_set():
                    raise CrawlCancelled()
                if index > 0:
                    self._human_pause(page, cancel_event, f"准备查看第 {index + 1} 条素材")
                progress(45 + int(48 * index / max(1, len(raw_items))), f"解析第 {index + 1}/{len(raw_items)} 条视频")
                self._capture_one_media(context, page, raw, index, cancel_event)
                raw["_cover_file"] = raw.get("_cover_file") or {}
                raw["_video_file"] = raw.get("_video_file") or {}
                self._log("info", f"第 {index + 1} 条完成：{raw.get('title', '')[:28]}", rank=index + 1, video_downloaded=bool(raw.get("_video_file", {}).get("ok")), cover_downloaded=bool(raw.get("_cover_file", {}).get("ok")))
            items = [self._normalize_item(item) for item in raw_items]
            progress(94, "整理抓取结果并准备入库")
            try:
                settings.target_state_path.parent.mkdir(parents=True, exist_ok=True)
                context.storage_state(path=str(settings.target_state_path))
            except Exception:
                pass
            return {"items": items, "total_results": total_results, "captured_at": iso_utc(utcnow()), "incoming_dir": str(self.incoming_dir), "filters_applied": filters, "search_response_count": len(self.search_responses)}
        finally:
            self._capture_media = False
            self._close(playwright, browser)

    def cleanup_incoming(self, keep: bool = False) -> None:
        if keep:
            return
        try:
            if self.incoming_dir.exists() and settings.incoming_dir in self.incoming_dir.parents:
                shutil.rmtree(self.incoming_dir, ignore_errors=True)
        except Exception:
            pass

    def _crawl_mock(self, filters: dict[str, Any], *, cancel_event: threading.Event | None, progress: Callable[[int, str], None]) -> dict[str, Any]:
        """Build local test data only; this branch never launches a browser or opens a network connection."""
        if cancel_event and cancel_event.is_set():
            raise CrawlCancelled()
        mock_dir = Path(os.getenv("CMM_MOCK_MEDIA_DIR") or str(settings.data_dir / "mock_media"))
        video_path = mock_dir / "mock_video.mp4"
        cover_path = mock_dir / "mock_cover.png"
        if not video_path.is_file() or not cover_path.is_file():
            raise CrawlError("Mock 素材不存在。请将 mock_video.mp4 和 mock_cover.png 放入 CMM_MOCK_MEDIA_DIR（默认数据目录下的 mock_media）后重试。")
        progress(15, "本地 Mock：准备测试素材")
        video_bytes = video_path.read_bytes()
        cover_bytes = cover_path.read_bytes()
        if cancel_event and cancel_event.is_set():
            raise CrawlCancelled()
        video_sha = sha256_bytes(video_bytes)
        cover_sha = sha256_bytes(cover_bytes)

        items: list[dict[str, Any]] = []
        stamp = utcnow().strftime("%Y%m%d%H%M%S%f")
        for index in range(max(1, min(3, int(self.options.top_n)))):
            if cancel_event and cancel_event.is_set():
                raise CrawlCancelled()
            progress(30 + index * 20, f"本地 Mock：生成第 {index + 1} 条测试素材")
            video_id = f"mock-local-{stamp}-{index + 1}"
            incoming = self.incoming_dir / f"item_{index + 1}"
            incoming.mkdir(parents=True, exist_ok=True)
            video_copy = incoming / "mock_video.mp4"
            cover_copy = incoming / "mock_cover.png"
            if self.options.download_video:
                video_copy.write_bytes(video_bytes)
            if self.options.download_cover:
                cover_copy.write_bytes(cover_bytes)
            items.append(
                {
                    "rank": index + 1,
                    "platform": "douyin",
                    "platform_video_id": video_id,
                    "title": f"本地 Mock 素材 {index + 1}（非平台数据）",
                    "author_name": "本地 Mock 测试",
                    "author_url": "",
                    "author_avatar_url": "",
                    "followers_text": "Mock",
                    "followers_value": 100 + index,
                    "run_score": 80 - index,
                    "delivery_days": 1,
                    "delivery_period": "本地测试",
                    "like_count": 10 + index,
                    "comment_count": 2,
                    "share_count": 1,
                    "like_text": str(10 + index),
                    "comment_text": "2",
                    "share_text": "1",
                    "cover_url": "",
                    "source_url": "",
                    "publish_date": "",
                    "duration_seconds": 3,
                    "raw": {"mock": True},
                    "media_capture": {"mp4_url": ""},
                    "_video_file": {"ok": True, "path": str(video_copy), "sha256": video_sha, "size_bytes": len(video_bytes), "mime_type": "video/mp4", "ext": ".mp4"} if self.options.download_video else {"ok": False, "error": "Mock 未生成视频"},
                    "_cover_file": {"ok": True, "path": str(cover_copy), "sha256": cover_sha, "size_bytes": len(cover_bytes), "mime_type": "image/png", "ext": ".png"} if self.options.download_cover else {"ok": False, "error": "Mock 未生成封面"},
                }
            )
            self._log("info", f"本地 Mock 生成第 {index + 1} 条测试素材", rank=index + 1)
        progress(94, "本地 Mock：整理测试结果")
        return {"items": items, "total_results": len(items), "captured_at": iso_utc(utcnow()), "incoming_dir": str(self.incoming_dir), "filters_applied": filters, "search_response_count": 0}

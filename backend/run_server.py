from __future__ import annotations

import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import uvicorn  # noqa: E402

from app.config import mock_crawl_enabled, settings  # noqa: E402


def open_browser_later(url: str) -> None:
    if os.getenv("CMM_NO_BROWSER", "").lower() in {"1", "true", "yes"}:
        return
    def _open() -> None:
        time.sleep(1.8)
        try:
            webbrowser.open(url)
        except Exception:
            pass
    threading.Thread(target=_open, daemon=True).start()


def self_check() -> int:
    """Local packaging diagnostics only: never opens the target site or starts the server."""
    import json

    from app.services.crawler import chrome_executable

    result: dict[str, object] = {
        "version": "1.0.0",
        "frozen": bool(getattr(sys, "frozen", False)),
        "data_dir": str(settings.data_dir),
        "static_dir": str(settings.static_dir),
        "frontend_built": (settings.static_dir / "index.html").is_file(),
        "chrome_path": chrome_executable() or "",
        "playwright_driver_ok": False,
        "chrome_launch_ok": False,
    }
    playwright = browser = None
    try:
        from playwright.sync_api import sync_playwright

        playwright = sync_playwright().start()
        result["playwright_driver_ok"] = True
        executable = chrome_executable()
        if not executable:
            result["browser_guidance"] = "未找到可用浏览器。请安装 Chrome/Edge，或设置 CMM_CHROME_PATH 后重试。"
        else:
            browser = playwright.chromium.launch(
                executable_path=executable,
                headless=True,
                args=["--no-first-run", "--no-default-browser-check"],
            )
            page = browser.new_page()
            page.goto("about:blank")
            page.close()
            result["chrome_launch_ok"] = True
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {str(exc)[:240]}"
    finally:
        for item in (browser, playwright):
            try:
                if item is not None:
                    item.close() if item is browser else item.stop()
            except Exception:
                pass
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["playwright_driver_ok"] and result["chrome_launch_ok"] and result["frontend_built"] else 1


def main() -> None:
    if "--version" in sys.argv:
        print("ChanmamaLiveManager 1.0.0")
        return
    if "--self-check" in sys.argv:
        raise SystemExit(self_check())
    if mock_crawl_enabled():
        os.environ["CMM_DISABLE_SCHEDULER"] = "1"
        print("本地 Mock 演示模式：不会访问真实目标站；停机请关闭本窗口。")
    host = settings.host
    port = settings.port
    url = f"http://{host}:{port}/"
    open_browser_later(url)
    uvicorn.run("app.main:app", host=host, port=port, log_level=os.getenv("CMM_LOG_LEVEL", "info"), access_log=False)


if __name__ == "__main__":
    main()

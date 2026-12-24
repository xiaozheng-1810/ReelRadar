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

from app.config import settings  # noqa: E402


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


def main() -> None:
    host = settings.host
    port = settings.port
    url = f"http://{host}:{port}/"
    open_browser_later(url)
    uvicorn.run("app.main:app", host=host, port=port, log_level=os.getenv("CMM_LOG_LEVEL", "info"), access_log=False)


if __name__ == "__main__":
    main()

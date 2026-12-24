from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _default_data_dir() -> Path:
    env_dir = os.getenv("CMM_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    if getattr(sys, "frozen", False):
        base = os.getenv("LOCALAPPDATA") or os.getenv("APPDATA") or str(Path.home())
        return Path(base) / "ChanmamaLiveManager"
    return _project_root() / "data"


def _static_dir() -> Path:
    configured = os.getenv("CMM_STATIC_DIR")
    if configured:
        return Path(configured).expanduser().resolve()
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "frontend_dist"
    return _project_root() / "frontend" / "dist"


def _chrome_path() -> str | None:
    configured = os.getenv("CMM_CHROME_PATH")
    if configured and Path(configured).exists():
        return configured
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return None


@dataclass(frozen=True)
class Settings:
    project_root: Path
    data_dir: Path
    media_dir: Path
    incoming_dir: Path
    target_state_path: Path
    database_path: Path
    static_dir: Path
    target_url: str
    target_origin: str
    chrome_path: str | None
    session_days: int
    default_top_n: int
    default_min_delay: float
    default_max_delay: float
    scheduler_min_interval_minutes: int

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path.as_posix()}"


def load_settings() -> Settings:
    # Local .env is optional. Real credentials belong only in environment variables,
    # never in source files, frontend builds, logs, or version control.
    load_dotenv(_project_root() / ".env", override=False)
    data_dir = _default_data_dir()
    media_dir = data_dir / "media"
    incoming_dir = media_dir / "_incoming"
    target_dir = data_dir / "target_session"
    for path in (data_dir, media_dir, incoming_dir, target_dir):
        path.mkdir(parents=True, exist_ok=True)
    return Settings(
        project_root=_project_root(),
        data_dir=data_dir,
        media_dir=media_dir,
        incoming_dir=incoming_dir,
        target_state_path=target_dir / "state.json",
        database_path=data_dir / "app.db",
        static_dir=_static_dir(),
        target_url=os.getenv(
            "CMM_TARGET_URL",
            "https://cy.chanmama.com/case/liveDrainageSearch/",
        ),
        target_origin=os.getenv("CMM_TARGET_ORIGIN", "https://cy.chanmama.com"),
        chrome_path=_chrome_path(),
        session_days=int(os.getenv("CMM_SESSION_DAYS", "14")),
        default_top_n=min(10, max(1, int(os.getenv("CMM_TOP_N", "10")))),
        default_min_delay=float(os.getenv("CMM_MIN_DELAY_SECONDS", "5")),
        default_max_delay=float(os.getenv("CMM_MAX_DELAY_SECONDS", "12")),
        scheduler_min_interval_minutes=max(
            15, int(os.getenv("CMM_SCHEDULER_MIN_INTERVAL_MINUTES", "15"))
        ),
    )


settings = load_settings()

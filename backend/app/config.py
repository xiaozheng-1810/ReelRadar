from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def mock_crawl_enabled() -> bool:
    return os.getenv("CMM_MOCK_CRAWL", "").strip().lower() in {"1", "true", "yes", "on"}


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
    real_crawl_cooldown_minutes: int
    real_crawl_min_interval_minutes: int
    real_crawl_daily_limit: int
    host: str
    port: int

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path.as_posix()}"


def validate_data_paths(config: Settings) -> None:
    """Ensure every mutable runtime path stays inside the configured data directory."""
    data_dir = config.data_dir.resolve()
    runtime_paths = {
        "database_path": config.database_path,
        "media_dir": config.media_dir,
        "incoming_dir": config.incoming_dir,
        "target_state_path": config.target_state_path,
    }
    for label, path in runtime_paths.items():
        resolved = path.resolve()
        try:
            resolved.relative_to(data_dir)
        except ValueError as exc:
            raise RuntimeError(f"运行时路径 {label} 不在数据目录内：{resolved}") from exc


def load_settings() -> Settings:
    # Local .env is optional. Real credentials belong only in environment variables,
    # never in source files, frontend builds, logs, or version control.
    if not getattr(sys, "frozen", False):
        # A packaged application must not read a developer .env next to the project.
        load_dotenv(_project_root() / ".env", override=False)
    data_dir = _default_data_dir()
    media_dir = data_dir / "media"
    incoming_dir = media_dir / "_incoming"
    target_dir = data_dir / "target_session"
    min_delay = max(5.0, float(os.getenv("CMM_MIN_DELAY_SECONDS", "5")))
    max_delay = max(min_delay, float(os.getenv("CMM_MAX_DELAY_SECONDS", "12")))
    port = int(os.getenv("CMM_PORT", "8765"))
    if not 1 <= port <= 65535:
        raise RuntimeError(f"CMM_PORT 必须在 1-65535 之间，当前值：{port}")
    for path in (data_dir, media_dir, incoming_dir, target_dir):
        path.mkdir(parents=True, exist_ok=True)
    configured = Settings(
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
        session_days=max(1, int(os.getenv("CMM_SESSION_DAYS", "14"))),
        default_top_n=min(10, max(1, int(os.getenv("CMM_TOP_N", "10")))),
        default_min_delay=min_delay,
        default_max_delay=max_delay,
        scheduler_min_interval_minutes=max(
            15, int(os.getenv("CMM_SCHEDULER_MIN_INTERVAL_MINUTES", "15"))
        ),
        real_crawl_cooldown_minutes=max(0, int(os.getenv("CMM_RISK_COOLDOWN_MINUTES", "120"))),
        real_crawl_min_interval_minutes=max(0, int(os.getenv("CMM_REAL_CRAWL_MIN_INTERVAL_MINUTES", "60"))),
        real_crawl_daily_limit=max(0, int(os.getenv("CMM_REAL_CRAWL_DAILY_LIMIT", "2"))),
        host=os.getenv("CMM_HOST", "127.0.0.1"),
        port=port,
    )
    validate_data_paths(configured)
    return configured


settings = load_settings()
